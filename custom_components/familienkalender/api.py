"""Schlanker Client für die /api/ha-Schnittstelle des Familienkalenders."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import aiohttp


class FamilienkalenderError(Exception):
    """Server nicht erreichbar oder unerwartete Antwort."""


class FamilienkalenderAuthError(FamilienkalenderError):
    """Zugangsschlüssel ungültig oder widerrufen."""


class FamilienkalenderNotFound(FamilienkalenderError):
    """Eintrag gibt es nicht (mehr)."""


@dataclass(slots=True)
class TodoEntry:
    uid: str
    summary: str
    completed: bool
    description: str | None


@dataclass(slots=True)
class TodoListData:
    id: str
    name: str
    kind: str
    items: list[TodoEntry]


@dataclass(slots=True)
class Person:
    id: str
    name: str
    # ADMIN, MEMBER oder PET
    role: str


@dataclass(slots=True)
class TaskEntry:
    key: str
    task_id: str
    title: str
    notes: str | None
    assignee_id: str | None
    pet_id: str | None
    due_date: str
    done: bool
    time_of_day: str | None


@dataclass(slots=True)
class EventEntry:
    uid: str
    summary: str
    all_day: bool
    # Ganztägig YYYY-MM-DD (Ende inklusive), sonst ISO-Zeitpunkt
    start: str
    end: str
    description: str | None
    location: str | None
    participant_ids: list[str]
    # event, birthday, holiday oder school-holiday
    kind: str


@dataclass(slots=True)
class Snapshot:
    today: str
    lists: dict[str, TodoListData]
    people: dict[str, Person]
    tasks: list[TaskEntry]


class FamilienkalenderApi:
    """Ruft die App über HTTPS auf; Anmeldung per Bearer-Token."""

    def __init__(self, session: aiohttp.ClientSession, url: str, token: str) -> None:
        self._session = session
        self._base = url.rstrip("/") + "/api/ha"
        self._headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    async def _request(
        self,
        method: str,
        path: str,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> Any:
        try:
            async with self._session.request(
                method,
                self._base + path,
                headers=self._headers,
                json=json,
                params=params,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 401:
                    raise FamilienkalenderAuthError("Zugangsschlüssel ungültig")
                if resp.status == 404:
                    raise FamilienkalenderNotFound(path)
                if resp.status >= 400:
                    raise FamilienkalenderError(f"HTTP {resp.status}")
                if resp.status == 204:
                    return None
                return await resp.json()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise FamilienkalenderError(str(err)) from err

    async def snapshot(self) -> Snapshot:
        """Listen, Personen und die heutigen Aufgaben in einem Abruf."""
        data = await self._request("GET", "/snapshot")
        return Snapshot(
            # Ältere App-Versionen liefern nur Listen
            today=data.get("today", date.today().isoformat()),
            lists={
                raw["id"]: TodoListData(
                    id=raw["id"],
                    name=raw["name"],
                    kind=raw["kind"],
                    items=[
                        TodoEntry(
                            uid=i["uid"],
                            summary=i["summary"],
                            completed=i["status"] == "completed",
                            description=i.get("description"),
                        )
                        for i in raw["items"]
                    ],
                )
                for raw in data["lists"]
            },
            people={p["id"]: Person(id=p["id"], name=p["name"], role=p["role"]) for p in data.get("people", [])},
            tasks=[
                TaskEntry(
                    key=t["key"],
                    task_id=t["taskId"],
                    title=t["title"],
                    notes=t.get("notes"),
                    assignee_id=t.get("assigneeId"),
                    pet_id=t.get("petId"),
                    due_date=t["dueDate"],
                    done=t["done"],
                    time_of_day=t.get("timeOfDay"),
                )
                for t in data.get("tasks", [])
            ],
        )

    async def events(self, start: date, end: date) -> list[EventEntry]:
        """Termine von `start` bis `end` (inklusive, höchstens 120 Tage)."""
        data = await self._request("GET", "/events", params={"from": start.isoformat(), "to": end.isoformat()})
        return [
            EventEntry(
                uid=e["uid"],
                summary=e["summary"],
                all_day=e["allDay"],
                start=e["start"],
                end=e["end"],
                description=e.get("description"),
                location=e.get("location"),
                participant_ids=e.get("participantIds", []),
                kind=e.get("kind", "event"),
            )
            for e in data
        ]

    async def complete_task(self, task_id: str, due_date: str, done: bool) -> None:
        await self._request("POST", f"/tasks/{task_id}/complete", {"date": due_date, "done": done})

    async def add_item(self, list_id: str, summary: str, description: str | None) -> None:
        await self._request("POST", f"/lists/{list_id}/items", {"summary": summary, "description": description})

    async def update_item(self, uid: str, summary: str, completed: bool, description: str | None) -> None:
        await self._request(
            "PATCH",
            f"/items/{uid}",
            {
                "summary": summary,
                "status": "completed" if completed else "needs_action",
                "description": description,
            },
        )

    async def delete_item(self, uid: str) -> None:
        await self._request("DELETE", f"/items/{uid}")
