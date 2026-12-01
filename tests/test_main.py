from fastapi.testclient import TestClient
import app.main as main_module

client = TestClient(main_module.app)

def setup_function():
    main_module.teams_db.clear()
    main_module.matches_db.clear()
    main_module.team_id_counter = 1
    main_module.match_id_counter = 1

def test_health_check():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_create_teams_and_duplicate_validation():
    res1 = client.post("/teams", json={"name": "ФК Вымпел", "city": "Москва"})
    assert res1.status_code == 201
    assert res1.json()["name"] == "ФК Вымпел"

    # Проверка дубликата названия
    res_dup = client.post("/teams", json={"name": "фк вымпел"})
    assert res_dup.status_code == 400

def test_match_validation():
    t1 = client.post("/teams", json={"name": "Спарта"}).json()

    # Игра с самим собой
    res_self = client.post("/matches", json={
        "home_team_id": t1["id"],
        "away_team_id": t1["id"],
        "home_goals": 2,
        "away_goals": 1
    })
    assert res_self.status_code == 400

    # Игра с несуществующей командой
    res_missing = client.post("/matches", json={
        "home_team_id": t1["id"],
        "away_team_id": 999,
        "home_goals": 1,
        "away_goals": 0
    })
    assert res_missing.status_code == 404

def test_standings_calculation_and_sorting():
    t1 = client.post("/teams", json={"name": "Торпедо"}).json()
    t2 = client.post("/teams", json={"name": "Локомотив"}).json()
    t3 = client.post("/teams", json={"name": "Динамо"}).json()

    # Торпедо 3 : 1 Локомотив (Торпедо +3 очка, разница +2)
    client.post("/matches", json={"home_team_id": t1["id"], "away_team_id": t2["id"], "home_goals": 3, "away_goals": 1})
    # Динамо 1 : 0 Локомотив (Динамо +3 очка, разница +1)
    client.post("/matches", json={"home_team_id": t3["id"], "away_team_id": t2["id"], "home_goals": 1, "away_goals": 0})
    # Динамо 2 : 2 Локомотив (Ничья: по +1 очку)
    client.post("/matches", json={"home_team_id": t3["id"], "away_team_id": t2["id"], "home_goals": 2, "away_goals": 2})

    standings = client.get("/standings").json()
    assert len(standings) == 3

    # 1 место: Динамо (4 очка)
    assert standings[0]["team_name"] == "Динамо"
    assert standings[0]["points"] == 4
    assert standings[0]["position"] == 1

    # 2 место: Торпедо (3 очка)
    assert standings[1]["team_name"] == "Торпедо"
    assert standings[1]["points"] == 3
    assert standings[1]["goal_diff"] == 2

    # 3 место: Локомотив (1 очко)
    assert standings[2]["team_name"] == "Локомотив"
    assert standings[2]["points"] == 1
