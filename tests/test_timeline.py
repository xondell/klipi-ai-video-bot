from app.video.timeline import plan_scene_boundaries

def test_timeline_covers_track():
    x=plan_scene_boundaries(20.5,6,[])
    assert x[0][0]==0 and x[-1][1]==20.5
    assert all(b>a for a,b in x)
    assert sum(b-a for a,b in x)==20.5
