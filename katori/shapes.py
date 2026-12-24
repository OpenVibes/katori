"""What requests may contain. Unknown fields are refused: a nutrient number must never slip in unnoticed."""

from __future__ import annotations

from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .nutrients import NUTRIENTS

Unit = Literal["piece", "slice", "katori", "bowl", "glass", "cup", "plate", "tbsp", "tsp", "serving", "g"]
Slot = Literal["breakfast", "lunch", "snack", "dinner"]
Diet = Literal["veg", "egg", "non-veg"]
Mode = Literal["agent_then_local", "agent", "local"]
Barcode = Annotated[str, Field(pattern=r"^\d{8,14}$")]
Name = Annotated[str, Field(min_length=1, max_length=80)]
NO_NUMBERS = "Nutrient numbers aren't accepted. Send food and grams."
NUTRIENT_WORDS = {"calories", "calorie", "energy", "protein", "carbs", "carbohydrates", "fat", "fibre", "fiber", "sugar", "sodium", "nutrients",
                  "totals", "per100", *NUTRIENTS}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class FoodAmount(Strict):
    food: str | None = Field(None, description="Food id, such as dish:roti")
    name: str | None = Field(None, max_length=80, description="Name, when you have no id")
    count: float | None = Field(None, description="How many of the unit")
    unit: Unit | None = None
    grams: float | None = Field(None, description="Total weight of this food")


class AnswerItem(FoodAmount):
    confidence: Literal["high", "medium", "low"]


class Answer(Strict):
    items: list[AnswerItem] = Field(max_length=30, description="1 to 30 foods; [] together with a problem")
    claim: str | None = Field(None, description="From take_meal. Only a full key may leave it out, to fix a meal the user talks about")
    note: str = Field("", max_length=200, description="A short remark for the user, such as: Couldn't see under the rice")
    problem: Literal["not_food", "unreadable"] | None = None

    @model_validator(mode="after")
    def _one_or_the_other(self) -> Answer:
        if bool(self.items) == bool(self.problem):
            raise ValueError("Send 1 to 30 items, or no items together with a problem.")
        return self


class MealInput(Strict):
    client_id: UUID | None = None
    eaten_at: str | None = None
    slot: Slot | None = None
    words: str | None = Field(None, max_length=500)
    barcode: Barcode | None = None
    copy_of: int | None = None
    favourite_id: int | None = None
    items: list[FoodAmount] | None = Field(None, min_length=1, max_length=30)
    count: float | None = None
    unit: Unit | None = None
    grams: float | None = None


class MealPatch(Strict):
    slot: Slot | None = None
    eaten_at: str | None = None
    words: str | None = Field(None, max_length=500)
    confirmed: bool | None = None


class ItemPatch(Strict):
    food: str | None = None
    count: float | None = None
    unit: Unit | None = None
    grams: float | None = None
    learn: bool = True


class AnalyseIn(Strict):
    path: Literal["agent", "local"] | None = None


class FoodIn(Strict):
    name: str | None = Field(None, max_length=80)
    aliases: list[str] | None = None
    based_on: str | None = None
    strength: float | None = Field(None, ge=0.3, le=2)
    per100: dict[Literal["kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg", "iron_mg", "calcium_mg", "b12_ug",
                         "vitd_ug", "water_g"], Annotated[float, Field(ge=0, le=100000)] | None] | None = None
    diet: Diet | None = None
    group: str | None = Field(None, max_length=40)


class PortionIn(Strict):
    food: str
    unit: Unit
    grams: float


class FavouriteIn(Strict):
    meal_id: int
    name: str = Field("", max_length=80)


class ProfileIn(Strict):
    sex: Literal["female", "male", "other"] | None = None
    birth_year: int | None = Field(None, ge=1900, le=2100)
    height_cm: float | None = Field(None, ge=80, le=250)
    weight_kg: float | None = Field(None, ge=20, le=400)
    activity: Literal["sitting", "light", "moderate", "active", "very_active"] | None = None
    goal: Literal["lose", "keep", "gain"] | None = None
    rate_kg_week: Literal[0.25, 0.5, 0.75] | None = None
    diet: Diet | None = None
    protein_per_kg: float | None = Field(None, ge=0.6, le=3)
    carbs_share: int | None = Field(None, ge=0, le=100)
    own: dict[str, Annotated[float, Field(ge=0, le=20000)] | None] | None = Field(
        None, description="The user's own targets, such as {\"kcal\": 2000}; null removes one")

    def sent(self) -> dict[str, Any]:
        """Only what was sent. Body fields may be emptied with null, the choices can't be."""
        can_be_empty = {"sex", "birth_year", "height_cm", "activity"}
        return {k: v for k, v in self.model_dump(exclude_unset=True).items() if v is not None or k in can_be_empty}


class WeightIn(Strict):
    kg: float = Field(ge=20, le=400)
    at: str | None = None
    client_id: UUID | None = None


class WaterIn(Strict):
    ml: int = Field(ge=10, le=3000)
    at: str | None = None
    client_id: UUID | None = None


class SuggestedFood(Strict):
    food: str
    grams: float = Field(ge=1, le=5000)


class SuggestionIn(Strict):
    text: str = Field(max_length=200, description="One plain sentence without any nutrient numbers")
    foods: list[SuggestedFood] = Field(default_factory=list, max_length=4)
    day: str | None = Field(None, description="today (default) or yesterday")


class Nudge(Strict):
    on: bool | None = None
    at: str | None = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class Nudges(Strict):
    lunch: Nudge | None = None
    evening: Nudge | None = None


class SettingsIn(Strict):
    analysis: Mode | None = None
    nudges: Nudges | None = None
    note_seen: bool | None = None


def sentence(errors: list[Any]) -> str:
    """The first mistake of a request, for a person."""
    e = errors[0] if errors else {}
    loc = [str(x) for x in e.get("loc", ()) if x not in ("body", "query", "path")]
    if e.get("type") == "extra_forbidden":
        return NO_NUMBERS if loc and loc[-1].lower() in NUTRIENT_WORDS else f"Unknown field: {'.'.join(loc)}."
    text = str(e.get("msg", "This request can't be read.")).removeprefix("Value error, ")
    return text if e.get("type") == "value_error" else f"{'.'.join(loc)}: {text}" if loc else text


def plain(model: BaseModel) -> dict[str, Any]:
    """Only the fields that were sent, as JSON values."""
    return model.model_dump(mode="json", exclude_none=True)
