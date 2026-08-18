from app.video.timeline import provider_request_durations

def test_scene_duration_mapping():
    assert provider_request_durations("veo-3.1-fast-generate-preview",2)==[4.0]
    assert provider_request_durations("veo-3.1-fast-generate-preview",5)==[6.0]
    assert provider_request_durations("veo-3.1-fast-generate-preview",7)==[8.0]
    assert provider_request_durations("veo-3.1-fast-generate-preview",10)==[6.0,4.0]
    assert provider_request_durations("gemini-omni-flash-preview",2)==[3.0]
