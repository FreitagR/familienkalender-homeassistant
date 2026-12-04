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


class FamilienkalenderRejected(FamilienkalenderError):
    """Die App lehnt ab (z. B. schon eingetragen, nicht freigegeben) – Text zum Anzeigen."""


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
class Slot:
    slot: str
    time: str
    done: bool
    by: str | None


@dataclass(slots=True)
class PetCare:
    id: str
    name: str
    species: str | None
    feeding: list[Slot]
    walks: list[Slot]
    walkable: bool
    last_feed: str | None
    last_walk: str | None


@dataclass(slots=True)
class Medication:
    id: str
    person_id: str
    person: str
    name: str
    dose: str | None
    as_needed: bool
    today: list[Slot]
    last_given_at: str | None
    next_allowed_at: str | None


@dataclass(slots=True)
class Snapshot:
    today: str
    lists: dict[str, TodoListData]
    people: dict[str, Person]
    tasks: list[TaskEntry]
    pets: dict[str, PetCare]
    # None: für diesen Zugang nicht freigegeben (oder ältere App)
    medications: dict[str, Medication] | None


@dataclass(slots=True)
class Activity:
    """Ereignis aus der App (Aufgabe erledigt, angekommen, Tier versorgt …)."""

    id: str
    # task, trip, pet, medication, shopping
    area: str
    # erledigt, unterwegs, angekommen, gefuettert, gassi, gegeben, hinzugefuegt
    type: str
    at: str
    person: str | None
    person_id: str | None
    title: str
    by: str | None
    expected_at: str | None
    list_name: str | None


@dataclass(slots=True)
class ActivityPage:
    cursor: str
    arrivals: bool
    medications: bool
    events: list[Activity]


def _slots(raw: list[dict[str, Any]]) -> list[Slot]:
    return [Slot(slot=s["slot"], time=s["time"], done=s["done"], by=s.get("by")) for s in raw]


@dataclass(slots=True)
class DayInfo:
    date: str
    holiday: str | None
    school_free: str | None
    # [{"slot", "label", "title"}]
    meals: list[dict[str, str]]
    # [{"kind", "title"}]
    waste: list[dict[str, str]]


@dataclass(slots=True)
class WasteNext:
    key: str
    kind: str
    title: str
    color: str
    date: str


@dataclass(slots=True)
class CoParenting:
    link_id: str
    current: str
    home: bool
    children: list[str]
    nights_until: int | None
    # {"date", "time", "place", "to"} oder None
    next: dict[str, str | None] | None


@dataclass(slots=True)
class Birthday:
    name: str
    date: str
    turns: str | None


@dataclass(slots=True)
class Extras:
    today: DayInfo
    tomorrow: DayInfo
    waste: list[WasteNext]
    coparenting: list[CoParenting]
    birthdays: list[Birthday]


def _day(raw: dict[str, Any]) -> DayInfo:
    return DayInfo(
        date=raw["date"],
        holiday=raw.get("holiday"),
        school_free=raw.get("schoolFree"),
        meals=raw.get("meals", []),
        waste=raw.get("waste", []),
    )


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
                if resp.status in (400, 403, 409):
                    try:
                        message = (await resp.json()).get("message")
                    except (aiohttp.ContentTypeError, ValueError):
                        message = None
                    raise FamilienkalenderRejected(message if isinstance(message, str) else f"HTTP {resp.status}")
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
            pets={
                p["id"]: PetCare(
                    id=p["id"],
                    name=p["name"],
                    species=p.get("species"),
                    feeding=_slots(p.get("feeding", [])),
                    walks=_slots(p.get("walks", [])),
                    walkable=p.get("walkable", False),
                    last_feed=p.get("lastFeed"),
                    last_walk=p.get("lastWalk"),
                )
                for p in data.get("pets", [])
            },
            medications=(
                {
                    m["id"]: Medication(
                        id=m["id"],
                        person_id=m["personId"],
                        person=m["person"],
                        name=m["name"],
                        dose=m.get("dose"),
                        as_needed=m["asNeeded"],
                        today=_slots(m.get("today", [])),
                        last_given_at=m.get("lastGivenAt"),
                        next_allowed_at=m.get("nextAllowedAt"),
                    )
                    for m in data["medications"]
                }
                if data.get("medications") is not None
                else None
            ),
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

    async def extras(self) -> Extras | None:
        """Ferien, Feiertage, Müll, Essen, Wechselmodell und Geburtstage – None bei älteren App-Versionen."""
        try:
            data = await self._request("GET", "/extras")
        except FamilienkalenderNotFound:
            return None
        return Extras(
            today=_day(data["today"]),
            tomorrow=_day(data["tomorrow"]),
            waste=[WasteNext(key=w.get("key", w["kind"]), kind=w["kind"], title=w["title"], color=w["color"], date=w["date"]) for w in data.get("waste", [])],
            coparenting=[
                CoParenting(
                    link_id=c["linkId"],
                    current=c["current"],
                    home=c["home"],
                    children=c.get("children", []),
                    nights_until=c.get("nightsUntil"),
                    next=c.get("next"),
                )
                for c in data.get("coparenting", [])
            ],
            birthdays=[Birthday(name=b["name"], date=b["date"], turns=b.get("turns")) for b in data.get("birthdays", [])],
        )

    async def activity(self, since: str | None) -> ActivityPage | None:
        """Ereignisse seit `since` (ohne: nur Zeitmarke) – None bei älteren App-Versionen."""
        try:
            data = await self._request("GET", "/activity", params={"since": since} if since else None)
        except FamilienkalenderNotFound:
            return None
        enabled = data.get("enabled", {})
        return ActivityPage(
            cursor=data["cursor"],
            arrivals=bool(enabled.get("arrivals")),
            medications=bool(enabled.get("medications")),
            events=[
                Activity(
                    id=e["id"],
                    area=e["area"],
                    type=e["type"],
                    at=e["at"],
                    person=e.get("person"),
                    person_id=e.get("personId"),
                    title=e.get("title", ""),
                    by=e.get("by"),
                    expected_at=e.get("expectedAt"),
                    list_name=e.get("list"),
                )
                for e in data.get("events", [])
            ],
        )

    async def log_pet(self, pet_id: str, kind: str, name: str | None = None) -> None:
        """„Gefüttert“ (FEED) bzw. „Gassi“ (WALK) – die passende Zeit wählt die App."""
        await self._request("POST", f"/pets/{pet_id}/log", {"kind": kind, "name": name})

    async def give_medication(self, course_id: str, name: str | None = None) -> None:
        """„Gegeben“ für die fällige Zeit (bei Bedarf: jetzt)."""
        await self._request("POST", f"/medications/{course_id}/give", {"name": name})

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
