import io
import logging

import pytest

from deepdiff import DeepDiff, DeepHash
from deepdiff.deephash import UNPROCESSED_KEY, unprocessed


class _UnreadableStream(io.TextIOBase):
    """Minimal stream mimicking write-only/non-readable streams that raise on readline."""

    def readable(self) -> bool:
        return False

    def readline(self, size: int = -1) -> str:
        raise io.UnsupportedOperation("readline")


class _DuckTypedUnreadableStream:
    """Non-IOBase iterable mimicking stream wrappers that raise UnsupportedOperation."""

    def __iter__(self):
        return self

    def __next__(self):
        raise io.UnsupportedOperation("not readable")


class _ClosesMidIterationStream(io.StringIO):
    """Readable stream that closes itself after yielding its first line."""

    def __next__(self):
        line = super().__next__()
        if not self.closed:
            self.close()
        return line


class TestDeepHashStreams:
    def test_unreadable_stream_marked_unprocessed(self):
        stream = _UnreadableStream()
        result = DeepHash(stream)
        assert result[stream] is unprocessed
        assert stream in result[UNPROCESSED_KEY]

        result_ignore = DeepHash(stream, ignore_encoding_errors=True)
        assert result_ignore[stream] is unprocessed
        assert stream in result_ignore[UNPROCESSED_KEY]

    def test_write_only_file_marked_unprocessed(self, tmp_path):
        file_path = tmp_path / "write_only.txt"
        with open(file_path, "w", encoding="utf-8") as handle:
            result = DeepHash({"stream": handle})
            assert result[handle] is unprocessed
            assert handle in result[UNPROCESSED_KEY]

    def test_unreadable_raw_iobase_marked_unprocessed(self):
        stream = io.RawIOBase()
        result = DeepHash(stream)
        assert result[stream] is unprocessed
        assert stream in result[UNPROCESSED_KEY]

    def test_non_iobase_unsupported_operation_stream_marked_unprocessed(self):
        stream = _DuckTypedUnreadableStream()
        result = DeepHash(stream)
        assert result[stream] is unprocessed
        assert stream in result[UNPROCESSED_KEY]

    def test_logger_with_stream_handler_in_object(self):
        stream = _UnreadableStream()
        logger = logging.getLogger("deepdiff.test_issue_411")
        handler = logging.StreamHandler(stream)
        logger.addHandler(handler)
        try:
            payload = {"logger": logger, "value": 42}
            result = DeepHash(payload, ignore_encoding_errors=True)
            assert result[42] is not unprocessed
            assert stream in result[UNPROCESSED_KEY]
        finally:
            logger.removeHandler(handler)
            handler.close()

    def test_closed_stream_marked_unprocessed(self):
        stream = io.StringIO("hello\n")
        stream.close()
        result = DeepHash(stream)
        assert result[stream] is unprocessed
        assert stream in result[UNPROCESSED_KEY]

    def test_detached_stream_marked_unprocessed(self):
        stream = io.TextIOWrapper(io.BytesIO(b"hello\n"), encoding="utf-8")
        stream.detach()
        result = DeepHash(stream)
        assert result[stream] is unprocessed
        assert stream in result[UNPROCESSED_KEY]

    def test_stream_closed_mid_iteration_marked_unprocessed(self):
        stream = _ClosesMidIterationStream("line1\nline2\n")
        result = DeepHash(stream)
        assert result[stream] is unprocessed
        assert stream in result[UNPROCESSED_KEY]

    def test_readable_stream_still_hashed(self):
        stream = io.StringIO("hello\nworld\n")
        result = DeepHash(stream)
        assert result[stream] is not unprocessed
        assert UNPROCESSED_KEY not in result

    def test_invalid_utf8_stream_respects_ignore_encoding_errors(self):
        bad_stream_strict = io.TextIOWrapper(io.BytesIO(b"\xff\xfe\xfd"), encoding="utf-8")
        with pytest.raises(UnicodeDecodeError):
            DeepHash(bad_stream_strict, ignore_encoding_errors=False)

        bad_stream_ignored = io.TextIOWrapper(io.BytesIO(b"\xff\xfe\xfd"), encoding="utf-8")
        result = DeepHash(bad_stream_ignored, ignore_encoding_errors=True)
        assert result[bad_stream_ignored] is unprocessed
        assert bad_stream_ignored in result[UNPROCESSED_KEY]

    def test_element_errors_inside_list_are_not_swallowed(self):
        class _RaisingAttr:
            __slots__ = ["x"]

            def __getattr__(self, name):
                raise io.UnsupportedOperation("from attribute")

        with pytest.raises(io.UnsupportedOperation, match="from attribute"):
            DeepHash([1, _RaisingAttr()])

        def _failing_gen():
            yield 1
            raise ValueError("generator error")

        with pytest.raises(ValueError, match="generator error"):
            DeepHash(_failing_gen())

    def test_deepdiff_ignore_order_with_unreadable_stream(self):
        stream = _UnreadableStream()
        diff = DeepDiff({"items": [1, stream]}, {"items": [stream, 1]}, ignore_order=True)
        assert diff == {}
