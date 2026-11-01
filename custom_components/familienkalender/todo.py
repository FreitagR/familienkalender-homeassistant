"""Listen und Tagesaufgaben des Familienkalenders als To-do-Entitäten."""

from __future__ import annotations

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import Person, TaskEntry, TodoListData
from .coordinator import FamilienkalenderConfigEntry, FamilienkalenderCoordinator
from .entity import device_info

ICONS = {"SHOPPING": "mdi:cart-outline", "PACKING": "mdi:bag-suitcase-outline", "GENERIC": "mdi:format-list-checks"}
TIME_OF_DAY = {"MORNING": "Morgens", "AFTERNOON": "Nachmittags", "EVENING": "Abends"}
# Aufgaben ohne feste Person
ANYONE = "anyone"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FamilienkalenderConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    known_lists: set[str] = set()
    known_people: set[str] = set()
    async_add_entities([FamilienkalenderTaskList(coordinator, entry, None)])

    @callback
    def add_new() -> None:
        """Neue Listen und Personen erscheinen ohne Neustart."""
        snapshot = coordinator.data.snapshot
        lists = [list_id for list_id in snapshot.lists if list_id not in known_lists]
        known_lists.update(lists)
        # Tiere erledigen nichts selbst – ihre Pflege steht bei der Person, die dran ist
        people = [p.id for p in snapshot.people.values() if p.role != "PET" and p.id not in known_people]
        known_people.update(people)
        if lists or people:
            async_add_entities(
                [
                    *(FamilienkalenderTodoList(coordinator, entry, list_id) for list_id in lists),
                    *(FamilienkalenderTaskList(coordinator, entry, person_id) for person_id in people),
                ]
            )

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class FamilienkalenderTodoList(CoordinatorEntity[FamilienkalenderCoordinator], TodoListEntity):
    """Eine Liste der App (Einkauf, Packliste …) – in beide Richtungen bearbeitbar."""

    _attr_has_entity_name = True
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(
        self,
        coordinator: FamilienkalenderCoordinator,
        entry: FamilienkalenderConfigEntry,
        list_id: str,
    ) -> None:
        super().__init__(coordinator)
        self._list_id = list_id
        self._attr_unique_id = f"{entry.entry_id}_{list_id}"
        self._attr_device_info = device_info(entry)

    @property
    def _list(self) -> TodoListData | None:
        return self.coordinator.data.snapshot.lists.get(self._list_id)

    @property
    def available(self) -> bool:
        # In der App gelöschte Listen werden hier „nicht verfügbar“
        return super().available and self._list is not None

    @property
    def name(self) -> str | None:
        return self._list.name if self._list else None

    @property
    def icon(self) -> str | None:
        return ICONS.get(self._list.kind) if self._list else None

    @property
    def todo_items(self) -> list[TodoItem] | None:
        if not self._list:
            return None
        return [
            TodoItem(
                uid=i.uid,
                summary=i.summary,
                status=TodoItemStatus.COMPLETED if i.completed else TodoItemStatus.NEEDS_ACTION,
                description=i.description,
            )
            for i in self._list.items
        ]

    async def async_create_todo_item(self, item: TodoItem) -> None:
        await self.coordinator.api.add_item(self._list_id, item.summary or "", item.description)
        await self.coordinator.async_refresh()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        await self.coordinator.api.update_item(
            item.uid or "",
            item.summary or "",
            item.status == TodoItemStatus.COMPLETED,
            item.description,
        )
        await self.coordinator.async_refresh()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        for uid in uids:
            await self.coordinator.api.delete_item(uid)
        await self.coordinator.async_refresh()


class FamilienkalenderTaskList(CoordinatorEntity[FamilienkalenderCoordinator], TodoListEntity):
    """Heutige Aufgaben einer Person (bei „reihum“: wer heute dran ist) – nur abhaken."""

    _attr_has_entity_name = True
    _attr_supported_features = TodoListEntityFeature.UPDATE_TODO_ITEM

    def __init__(
        self,
        coordinator: FamilienkalenderCoordinator,
        entry: FamilienkalenderConfigEntry,
        person_id: str | None,
    ) -> None:
        super().__init__(coordinator)
        self._person_id = person_id
        self._attr_unique_id = f"{entry.entry_id}_tasks_{person_id or ANYONE}"
        self._attr_device_info = device_info(entry)

    @property
    def _person(self) -> Person | None:
        return self.coordinator.data.snapshot.people.get(self._person_id) if self._person_id else None

    @property
    def _tasks(self) -> list[TaskEntry]:
        return [t for t in self.coordinator.data.snapshot.tasks if t.assignee_id == self._person_id]

    @property
    def available(self) -> bool:
        return super().available and (self._person_id is None or self._person is not None)

    @property
    def name(self) -> str | None:
        if self._person_id is None:
            return "Aufgaben – wer Zeit hat"
        return f"Aufgaben {self._person.name}" if self._person else None

    @property
    def icon(self) -> str:
        return "mdi:checkbox-marked-circle-outline"

    def _description(self, t: TaskEntry) -> str | None:
        parts: list[str] = []
        if t.time_of_day:
            parts.append(TIME_OF_DAY[t.time_of_day])
        pet = self.coordinator.data.snapshot.people.get(t.pet_id) if t.pet_id else None
        if pet:
            parts.append(f"für {pet.name}")
        if t.notes:
            parts.append(t.notes)
        return " · ".join(parts) or None

    @property
    def todo_items(self) -> list[TodoItem] | None:
        return [
            TodoItem(
                uid=t.key,
                summary=t.title,
                status=TodoItemStatus.COMPLETED if t.done else TodoItemStatus.NEEDS_ACTION,
                description=self._description(t),
            )
            for t in self._tasks
        ]

    async def async_update_todo_item(self, item: TodoItem) -> None:
        task = next((t for t in self._tasks if t.key == item.uid), None)
        if task is None:
            return
        await self.coordinator.api.complete_task(task.task_id, task.due_date, item.status == TodoItemStatus.COMPLETED)
        await self.coordinator.async_refresh()
