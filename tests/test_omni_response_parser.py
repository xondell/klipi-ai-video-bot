from types import SimpleNamespace
import pytest
from app.video.providers.omni import parse_omni_video_output

def test_omni_inline_parser():
    data,uri=parse_omni_video_output(SimpleNamespace(output_video=SimpleNamespace(data=b"x",uri=None)))
    assert data==b"x" and uri is None

def test_omni_missing_video():
    with pytest.raises(RuntimeError): parse_omni_video_output(SimpleNamespace(output_video=None))
