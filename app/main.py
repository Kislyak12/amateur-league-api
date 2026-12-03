from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional

app = FastAPI(
    title="Amateur League Standings API",
    description="Серверное приложение для ведения турнирной таблицы любительской лиги (Тема 28)",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class TeamCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=50, description="Название команды")
    city: Optional[str] = Field(None, description="Город или район команды")

class Team(TeamCreate):
    id: int

class MatchCreate(BaseModel):
    home_team_id: int = Field(..., description="ID команды хозяев")
    away_team_id: int = Field(..., description="ID команды гостей")
    home_goals: int = Field(..., ge=0, description="Голы хозяев")
    away_goals: int = Field(..., ge=0, description="Голы гостей")

class Match(MatchCreate):
    id: int

class StandingRow(BaseModel):
    position: int
    team_id: int
    team_name: str
    played: int
    wins: int
    draws: int
    losses: int
    goals_for: int
    goals_against: int
    goal_diff: int
    points: int

teams_db: List[Team] = []
matches_db: List[Match] = []
team_id_counter = 1
match_id_counter = 1

@app.get("/", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "Amateur League Standings API"}

@app.post("/teams", response_model=Team, status_code=201, tags=["Teams"])
def create_team(team: TeamCreate):
    global team_id_counter
    for existing in teams_db:
        if existing.name.lower() == team.name.lower():
            raise HTTPException(status_code=400, detail="Команда с таким названием уже существует")
    new_team = Team(id=team_id_counter, **team.model_dump())
    teams_db.append(new_team)
    team_id_counter += 1
    return new_team

@app.get("/teams", response_model=List[Team], tags=["Teams"])
def get_teams():
    return teams_db

@app.delete("/teams/{team_id}", status_code=204, tags=["Teams"])
def delete_team(team_id: int):
    for index, team in enumerate(teams_db):
        if team.id == team_id:
            teams_db.pop(index)
            global matches_db
            matches_db = [m for m in matches_db if m.home_team_id != team_id and m.away_team_id != team_id]
            return
    raise HTTPException(status_code=404, detail="Команда не найдена")

@app.post("/matches", response_model=Match, status_code=201, tags=["Matches"])
def record_match(match: MatchCreate):
    global match_id_counter
    if match.home_team_id == match.away_team_id:
        raise HTTPException(status_code=400, detail="Команда не может играть сама с собой")

    team_ids = {t.id for t in teams_db}
    if match.home_team_id not in team_ids or match.away_team_id not in team_ids:
        raise HTTPException(status_code=404, detail="Одна или обе команды не найдены")

    new_match = Match(id=match_id_counter, **match.model_dump())
    matches_db.append(new_match)
    match_id_counter += 1
    return new_match

@app.get("/matches", response_model=List[Match], tags=["Matches"])
def get_matches():
    return matches_db

@app.get("/standings", response_model=List[StandingRow], tags=["Standings"])
def get_standings():
    stats = {
        t.id: {
            "team_id": t.id,
            "team_name": t.name,
            "played": 0,
            "wins": 0,
            "draws": 0,
            "losses": 0,
            "goals_for": 0,
            "goals_against": 0,
            "goal_diff": 0,
            "points": 0,
        }
        for t in teams_db
    }

    for m in matches_db:
        home = stats[m.home_team_id]
        away = stats[m.away_team_id]

        home["played"] += 1
        away["played"] += 1
        home["goals_for"] += m.home_goals
        home["goals_against"] += m.away_goals
        away["goals_for"] += m.away_goals
        away["goals_against"] += m.home_goals

        if m.home_goals > m.away_goals:
            home["wins"] += 1
            home["points"] += 3
            away["losses"] += 1
        elif m.home_goals < m.away_goals:
            away["wins"] += 1
            away["points"] += 3
            home["losses"] += 1
        else:
            home["draws"] += 1
            away["draws"] += 1
            home["points"] += 1
            away["points"] += 1

    rows = []
    for data in stats.values():
        data["goal_diff"] = data["goals_for"] - data["goals_against"]
        rows.append(data)

    rows.sort(key=lambda r: (r["points"], r["goal_diff"], r["goals_for"]), reverse=True)

    return [
        StandingRow(position=idx + 1, **row)
        for idx, row in enumerate(rows)
    ]
