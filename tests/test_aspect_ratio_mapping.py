from app.video.timeline import native_aspect_ratio, output_dimensions

def test_aspect_ratio_mapping():
    assert output_dimensions("16:9")== (1280,720)
    assert output_dimensions("9:16")== (720,1280)
    assert output_dimensions("1:1")== (720,720)
    assert output_dimensions("4:5")== (720,900)
    assert native_aspect_ratio("4:5")=="9:16"
    assert native_aspect_ratio("1:1")=="16:9"
