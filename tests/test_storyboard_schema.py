from app.domain.schemas import Scene, Storyboard

def test_storyboard_schema_repairs_duration():
    s=Scene(id=1,start_time=0,end_time=4,target_duration=6,section="intro",description="d",subject="s",action="a",environment="e",shot_type="wide",camera_position="eye",camera_movement="dolly",lens="35mm",lighting="soft",mood="calm",prompt="p")
    assert s.target_duration==4
    assert Storyboard(scenes=[s]).scenes[0].id==1
