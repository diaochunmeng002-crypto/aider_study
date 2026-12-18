from __future__ import annotations

import json
import threading
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Iterator

from aider.llm_exchange_markdown import (
    render_request_markdown,
    write_request_markdown,
)


EXCHANGE_DIR_NAME = "llm_exchanges"

_exchange_root: Path | None = None
_session_root: Path | None = None
_session_dir: Path | None = None
_session_sequence = 0
_session_lock = threading.Lock()


def configure_llm_exchange_root(root: str | Path | None) -> None:
    """Set the project root used for per-call LLM request/response logs."""
    global _exchange_root, _session_root, _session_dir, _session_sequence
    new_root = Path(root).resolve() if root else None
    with _session_lock:
        if new_root != _exchange_root:
            _session_root = None
            _session_dir = None
            _session_sequence = 0
        _exchange_root = new_root


def start_llm_exchange(model: str, stream: bool, root: str | Path | None = None):
    exchange_root = Path(root).resolve() if root else _exchange_root
    if exchange_root is None:
        return LLMExchangeLogger.disabled(model=model, stream=stream)
    return LLMExchangeLogger(exchange_root, model=model, stream=stream)


def _get_session_dir(root: Path) -> Path:
    global _session_root, _session_dir, _session_sequence
    root = root.resolve()
    with _session_lock:
        if _session_root != root:
            _session_root = root
            _session_dir = None
            _session_sequence = 0
        if _session_dir is not None:
            return _session_dir

        exchange_root = root / EXCHANGE_DIR_NAME
        exchange_root.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")
        for suffix in range(1000):
            name = timestamp if suffix == 0 else f"{timestamp}_{suffix:03d}"
            session_dir = exchange_root / name
            try:
                session_dir.mkdir()
            except FileExistsError:
                continue
            _session_dir = session_dir
            return session_dir
        raise OSError(f"Unable to allocate LLM exchange session in {exchange_root}")


def _next_exchange_sequence() -> int:
    global _session_sequence
    with _session_lock:
        _session_sequence += 1
        return _session_sequence


def _json_value(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_value(item) for item in value]
    if hasattr(value, "model_dump"):
        try:
            return _json_value(value.model_dump(mode="json"))
        except (TypeError, ValueError):
            return _json_value(value.model_dump())
    if hasattr(value, "dict"):
        try:
            return _json_value(value.dict())
        except (TypeError, ValueError):
            pass
    return str(value)


def _json_dump(value: Any, *, indent: int | None = 2) -> str:
    return json.dumps(
        _json_value(value),
        ensure_ascii=False,
        indent=indent,
        sort_keys=False,
    )


def _stream_text(chunk: Any) -> tuple[str, str]:
    content = []
    reasoning = []
    try:
        choices = chunk.choices
    except (AttributeError, TypeError):
        return "", ""

    for choice in choices:
        try:
            delta = choice.delta
        except (AttributeError, TypeError):
            continue
        for attr, target in (
            ("content", content),
            ("reasoning_content", reasoning),
            ("reasoning", reasoning),
        ):
            value = getattr(delta, attr, None)
            if isinstance(value, str):
                target.append(value)
    return "".join(content), "".join(reasoning)


class LLMExchangeLogger:
    def __init__(self, root: Path, model: str, stream: bool, enabled: bool = True):
        self.enabled = enabled
        self.model = model
        self.stream = stream
        self.error: Exception | None = None
        self.timestamp = datetime.now().astimezone()
        self.request_path: Path | None = None
        self.request_markdown_path: Path | None = None
        self.response_path: Path | None = None
        self.markdown_error: Exception | None = None
        self._request_file = None
        self._response_file = None
        self._closed = False
        self._status_written = False
        self._stream_header_written = False
        self._response_text: list[str] = []
        self._reasoning_text: list[str] = []

        if not enabled:
            return

        try:
            self._open_files(root)
        except OSError as err:
            self._disable(err)

    @classmethod
    def disabled(cls, model: str, stream: bool):
        return cls(Path("."), model=model, stream=stream, enabled=False)

    def _open_files(self, root: Path) -> None:
        log_dir = _get_session_dir(root)
        for _ in range(1000):
            sequence = _next_exchange_sequence()
            base = f"{sequence:06d}"
            request_path = log_dir / f"{base}_req.txt"
            response_path = log_dir / f"{base}_res.txt"
            try:
                request_file = request_path.open("x", encoding="utf-8")
            except FileExistsError:
                continue

            try:
                response_file = response_path.open("x", encoding="utf-8")
            except FileExistsError:
                request_file.close()
                request_path.unlink(missing_ok=True)
                continue

            self.request_path = request_path
            self.response_path = response_path
            self._request_file = request_file
            self._response_file = response_file
            self._response_file.write(
                "Aider <=> LLM Response\n"
                f"Timestamp: {self.timestamp.isoformat()}\n"
                f"Session: {log_dir.name}\n"
                f"Model: {self.model}\n"
                f"Stream: {self.stream}\n"
                "Status: pending\n\n"
            )
            self._response_file.flush()
            return

        raise OSError(f"Unable to allocate exchange log names in {log_dir}")

    def _disable(self, err: Exception) -> None:
        self.enabled = False
        self.error = err
        for handle in (self._request_file, self._response_file):
            if handle is not None:
                try:
                    handle.close()
                except OSError:
                    pass

    def write_request(self, payload: dict[str, Any]) -> None:
        if not self.enabled or self._request_file is None:
            return
        try:
            self._request_file.write(
                "Aider <=> LLM Request\n"
                f"Timestamp: {self.timestamp.isoformat()}\n"
                f"Session: {self.request_path.parent.name}\n"
                f"Model: {self.model}\n"
                f"Stream: {self.stream}\n\n"
                "## Request payload\n"
                f"{_json_dump(payload)}\n"
            )
            self._request_file.close()
            self._request_file = None
        except Exception as err:
            self._disable(err)
            return

        self._write_request_markdown(payload)

    def _write_request_markdown(self, payload: dict[str, Any]) -> None:
        if self.request_path is None:
            return
        try:
            exchange_id = self.request_path.stem.removesuffix("_req")
            markdown = render_request_markdown(
                payload,
                exchange_id=exchange_id,
                timestamp=self.timestamp.isoformat(),
                session=self.request_path.parent.name,
                model=self.model,
                stream=self.stream,
                raw_filename=self.request_path.name,
            )
            self.request_markdown_path = write_request_markdown(
                self.request_path,
                markdown,
            )
        except Exception as err:
            # The raw request/response logs remain authoritative if the
            # generated Markdown view cannot be written.
            self.markdown_error = err

    def write_response(self, response: Any) -> None:
        if not self.enabled or self._response_file is None:
            return
        try:
            self._response_file.write("## Raw response\n")
            self._response_file.write(_json_dump(response))
            self._response_file.write("\n")
            self._response_file.flush()
        except Exception as err:
            self._disable(err)

    def wrap_stream(self, chunks: Iterable[Any]) -> Iterator[Any]:
        if not self.enabled:
            yield from chunks
            return

        source_completed = False
        try:
            for chunk in chunks:
                if self._response_file is not None:
                    try:
                        if not self._stream_header_written:
                            self._response_file.write("\n## Raw stream chunks (JSON Lines)\n")
                            self._stream_header_written = True
                        self._response_file.write(_json_dump(chunk, indent=None))
                        self._response_file.write("\n")
                        self._response_file.flush()
                    except Exception as err:
                        self._disable(err)

                content, reasoning = _stream_text(chunk)
                if content:
                    self._response_text.append(content)
                if reasoning:
                    self._reasoning_text.append(reasoning)
                yield chunk
            source_completed = True
        except BaseException as err:
            self.fail(err)
            raise
        finally:
            if source_completed:
                self.success()
            else:
                self.close()

    def write_stream_summary(self) -> None:
        if not self.enabled or self._response_file is None:
            return
        try:
            if self._response_text:
                self._response_file.write("\n## Concatenated content\n")
                self._response_file.write("".join(self._response_text))
                self._response_file.write("\n")
            if self._reasoning_text:
                self._response_file.write("\n## Concatenated reasoning\n")
                self._response_file.write("".join(self._reasoning_text))
                self._response_file.write("\n")
        except Exception as err:
            self._disable(err)

    def success(self) -> None:
        if not self.enabled or self._closed:
            return
        try:
            self.write_stream_summary()
            self._write_status("success")
        finally:
            self.close()

    def fail(self, err: BaseException) -> None:
        if not self.enabled or self._closed:
            return
        try:
            if self._response_file is not None:
                self._response_file.write("\n## Error\n")
                self._response_file.write(
                    "".join(traceback.format_exception(type(err), err, err.__traceback__))
                )
                self._response_file.write("\n")
            self._write_status("error")
        except Exception as log_err:
            self._disable(log_err)
        finally:
            self.close()

    def _write_status(self, status: str) -> None:
        if self._response_file is None:
            return
        try:
            self._response_file.write(f"\n## Status\n{status}\n")
            self._response_file.flush()
            self._status_written = True
        except Exception as err:
            self._disable(err)

    def close(self) -> None:
        if self._closed:
            return
        try:
            if self._response_file is not None and not self._status_written:
                self._write_status("incomplete")
        finally:
            for handle in (self._request_file, self._response_file):
                if handle is not None:
                    try:
                        handle.close()
                    except OSError:
                        pass
            self._request_file = None
            self._response_file = None
            self._closed = True
