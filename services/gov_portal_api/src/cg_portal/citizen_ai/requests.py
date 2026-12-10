"""A citizen's requests that wait on someone else: group safari permits and closure refunds.

`portal.citizen_tasks` is the record the assistant reads every turn and the "My requests" list
shows. A request is opened when the citizen sends it and updated from the events the gateway
publishes when an officer acts (`cg_portal.jobs`). Each update the citizen should see is also
written into the chat the request came from, in the citizen's language.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

from cg_common.ids import new_id
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.db import get_database
from cg_portal.models import (
    CitizenMessage,
    CitizenPendingAction,
    CitizenSession,
    CitizenTask,
    StaffNotification,
    utcnow,
)

GROUP_PERMIT = "group_permit"
REFUND = "refund"
# A closure or cancellation hit one of the citizen's bookings; choices wait in their chat.
PARK_CLOSURE = "park_closure"
TRAIN_CANCELLED = "train_cancelled"
# The officer undid the closure or cancellation before the citizen acted: the booking stands.
LIFTED = "lifted"

CLOSED_STATES = {
    "completed",
    "rejected",
    "failed",
    "approved",
    "cancelled",
    "resolved",
    "expired",
    LIFTED,
}
WAITING_ON_CITIZEN = {"input-required"}
# Closed requests stay in the assistant's context and the list this long.
RECENTLY_CLOSED_DAYS = 14

_NOTES: dict[tuple[str, str], dict[str, str]] = {
    (GROUP_PERMIT, "working"): {
        "en": (
            "Your group safari request for {date} ({jeeps} jeeps) is with the wildlife warden. "
            "We will tell you here and by email when they reply."
        ),
        "si": (
            "{date} දින ජීප් {jeeps} සඳහා ඔබගේ කණ්ඩායම් සෆාරි ඉල්ලීම වනජීවී පාලක වෙත යොමු කර ඇත. "
            "ඔවුන් පිළිතුරු දුන් විට අපි මෙහි සහ ඊමේල් මගින් දන්වන්නෙමු."
        ),
        "ta": (
            "{date} அன்று {jeeps} ஜீப்புகளுக்கான உங்கள் குழு சஃபாரி கோரிக்கை வனவிலங்கு "
            "காப்பாளரிடம் உள்ளது. அவர்கள் பதிலளித்ததும் இங்கும் மின்னஞ்சலிலும் தெரிவிப்போம்."
        ),
    },
    (GROUP_PERMIT, "input-required"): {
        "en": (
            "The wildlife warden offers a {start_time} start for your group safari on {date}. "
            "Reply here to accept or decline."
        ),
        "si": (
            "{date} දින ඔබගේ කණ්ඩායම් සෆාරිය {start_time} ට ආරම්භ කිරීමට වනජීවී පාලක යෝජනා කරයි. "
            "පිළිගැනීමට හෝ ප්‍රතික්ෂේප කිරීමට මෙහි පිළිතුරු දෙන්න."
        ),
        "ta": (
            "{date} அன்று உங்கள் குழு சஃபாரியை {start_time} மணிக்குத் தொடங்க வனவிலங்கு "
            "காப்பாளர் முன்மொழிகிறார். ஏற்க அல்லது மறுக்க இங்கே பதிலளிக்கவும்."
        ),
    },
    (GROUP_PERMIT, "completed"): {
        "en": "Your group safari on {date} is approved. Permits: {permits}.",
        "si": "{date} දින ඔබගේ කණ්ඩායම් සෆාරිය අනුමත කර ඇත. බලපත්‍ර: {permits}.",
        "ta": "{date} அன்று உங்கள் குழு சஃபாரி அங்கீகரிக்கப்பட்டது. அனுமதிகள்: {permits}.",
    },
    (GROUP_PERMIT, "rejected"): {
        "en": "The wildlife warden could not approve your group safari on {date}.",
        "si": "{date} දින ඔබගේ කණ්ඩායම් සෆාරිය අනුමත කිරීමට වනජීවී පාලකට නොහැකි විය.",
        "ta": "{date} அன்று உங்கள் குழு சஃபாரியை வனவிலங்கு காப்பாளரால் அங்கீகரிக்க முடியவில்லை.",
    },
    (REFUND, "pending"): {
        "en": "Your refund request for permit {permit_no} is with the wildlife warden.",
        "si": "{permit_no} බලපත්‍රය සඳහා ඔබගේ මුදල් ආපසු ගෙවීමේ ඉල්ලීම වනජීවී පාලක වෙත යොමු කර ඇත.",
        "ta": "அனுமதி {permit_no} க்கான உங்கள் பணத்திரும்பப் பெறும் கோரிக்கை வனவிலங்கு காப்பாளரிடம் உள்ளது.",
    },
    (REFUND, "approved"): {
        "en": "Your refund for permit {permit_no} is approved.",
        "si": "{permit_no} බලපත්‍රය සඳහා ඔබගේ මුදල් ආපසු ගෙවීම අනුමත කර ඇත.",
        "ta": "அனுமதி {permit_no} க்கான உங்கள் பணத்திரும்பப் பெறுதல் அங்கீகரிக்கப்பட்டது.",
    },
    (REFUND, "rejected"): {
        "en": "Your refund for permit {permit_no} was not approved.",
        "si": "{permit_no} බලපත්‍රය සඳහා ඔබගේ මුදල් ආපසු ගෙවීම අනුමත කර නැත.",
        "ta": "அனுமதி {permit_no} க்கான உங்கள் பணத்திரும்பப் பெறுதல் அங்கீகரிக்கப்படவில்லை.",
    },
    (PARK_CLOSURE, "input-required"): {
        "en": (
            "{target} is closed on {date}{reason}, so your safari permit {permit_no} is "
            "affected. {options}"
        ),
        "si": (
            "{date} දින {target} වසා ඇති බැවින්{reason} ඔබගේ සෆාරි බලපත්‍රය {permit_no} "
            "බලපෑමට ලක්ව ඇත. {options}"
        ),
        "ta": (
            "{date} அன்று {target} மூடப்பட்டுள்ளதால்{reason} உங்கள் சஃபாரி அனுமதி "
            "{permit_no} பாதிக்கப்பட்டுள்ளது. {options}"
        ),
    },
    (TRAIN_CANCELLED, "input-required"): {
        "en": (
            "Train {target} on {date} is cancelled{reason}, so your booking {permit_no} is "
            "affected. You can cancel it for a full refund below, or ask me here to find "
            "another train."
        ),
        "si": (
            "{date} දින {target} දුම්රිය අවලංගු කර ඇති බැවින්{reason} ඔබගේ වෙන්කිරීම "
            "{permit_no} බලපෑමට ලක්ව ඇත. සම්පූර්ණ මුදල් ආපසු ලබා ගැනීමට පහතින් එය අවලංගු කළ "
            "හැක, නැතහොත් වෙනත් දුම්රියක් සොයා ගැනීමට මෙහි මගෙන් අසන්න."
        ),
        "ta": (
            "{date} அன்று {target} ரயில் ரத்து செய்யப்பட்டதால்{reason} உங்கள் முன்பதிவு "
            "{permit_no} பாதிக்கப்பட்டுள்ளது. முழுப் பணத்தைத் திரும்பப் பெற கீழே அதை ரத்து "
            "செய்யலாம், அல்லது வேறு ரயிலைக் கண்டுபிடிக்க இங்கே என்னிடம் கேளுங்கள்."
        ),
    },
    (PARK_CLOSURE, LIFTED): {
        "en": (
            "{target} is open again on {date}, so your safari permit {permit_no} stands as "
            "booked. I have withdrawn the choices I prepared; there is nothing you need to do."
        ),
        "si": (
            "{date} දින {target} නැවත විවෘතයි, එබැවින් ඔබගේ සෆාරි බලපත්‍රය {permit_no} වෙන් කළ "
            "පරිදිම වලංගුයි. මා සූදානම් කළ තේරීම් ඉවත් කළෙමි; ඔබට කළ යුතු කිසිවක් නැත."
        ),
        "ta": (
            "{date} அன்று {target} மீண்டும் திறக்கப்பட்டுள்ளது, எனவே உங்கள் சஃபாரி அனுமதி "
            "{permit_no} முன்பதிவு செய்தபடியே செல்லுபடியாகும். நான் தயார் செய்த தேர்வுகளைத் "
            "திரும்பப் பெற்றுள்ளேன்; நீங்கள் எதுவும் செய்ய வேண்டியதில்லை."
        ),
    },
    (TRAIN_CANCELLED, LIFTED): {
        "en": (
            "Train {target} on {date} is running again, so your booking {permit_no} stands. "
            "I have withdrawn the choices I prepared; there is nothing you need to do."
        ),
        "si": (
            "{date} දින {target} දුම්රිය නැවත ධාවනය වේ, එබැවින් ඔබගේ වෙන්කිරීම {permit_no} "
            "වලංගුයි. මා සූදානම් කළ තේරීම් ඉවත් කළෙමි; ඔබට කළ යුතු කිසිවක් නැත."
        ),
        "ta": (
            "{date} அன்று {target} ரயில் மீண்டும் இயங்குகிறது, எனவே உங்கள் முன்பதிவு "
            "{permit_no} செல்லுபடியாகும். நான் தயார் செய்த தேர்வுகளைத் திரும்பப் "
            "பெற்றுள்ளேன்; நீங்கள் எதுவும் செய்ய வேண்டியதில்லை."
        ),
    },
}

_CLOSURE_OPTIONS = {
    True: {
        "en": "I have prepared two choices below: move to another open block, or get a refund. "
        "Tap the one you want.",
        "si": "මම පහතින් තේරීම් දෙකක් සූදානම් කර ඇත: වෙනත් විවෘත කලාපයකට මාරු වීම, නැතහොත් "
        "මුදල් ආපසු ලබා ගැනීම. ඔබට අවශ්‍ය එක ඔබන්න.",
        "ta": "கீழே இரண்டு தேர்வுகளைத் தயார் செய்துள்ளேன்: வேறு திறந்த பகுதிக்கு மாறுதல், "
        "அல்லது பணத்தைத் திரும்பப் பெறுதல். நீங்கள் விரும்புவதை அழுத்தவும்.",
    },
    False: {
        "en": "No other block has room that day, so I have prepared a refund below. Tap it "
        "to confirm.",
        "si": "එදින වෙනත් කිසිදු කලාපයක ඉඩ නැති බැවින් මම පහතින් මුදල් ආපසු ගෙවීමක් සූදානම් කර ඇත. තහවුරු කිරීමට එය ඔබන්න.",
        "ta": "அன்று வேறு எந்தப் பகுதியிலும் இடம் இல்லாததால் கீழே பணத்திரும்பப் பெறுதலைத் "
        "தயார் செய்துள்ளேன். உறுதிப்படுத்த அதை அழுத்தவும்.",
    },
}

_SMS: dict[str, dict[str, str]] = {
    PARK_CLOSURE: {
        "en": "CeylonGate: your safari on {date} is affected by a park closure. "
        "Open the app to move or get a refund.",
        "si": "CeylonGate: {date} දින ඔබගේ සෆාරියට උද්‍යාන වසා දැමීමක් බලපායි. "
        "මාරු වීමට හෝ මුදල් ආපසු ලබා ගැනීමට යෙදුම විවෘත කරන්න.",
        "ta": "CeylonGate: {date} அன்று உங்கள் சஃபாரி பூங்கா மூடலால் பாதிக்கப்பட்டுள்ளது. "
        "மாற அல்லது பணம் திரும்பப் பெற செயலியைத் திறக்கவும்.",
    },
    TRAIN_CANCELLED: {
        "en": "CeylonGate: your train on {date} is cancelled. Open the app to cancel for a "
        "refund or find another train.",
        "si": "CeylonGate: {date} දින ඔබගේ දුම්රිය අවලංගු කර ඇත. මුදල් ආපසු ලබා ගැනීමට හෝ "
        "වෙනත් දුම්රියක් සොයා ගැනීමට යෙදුම විවෘත කරන්න.",
        "ta": "CeylonGate: {date} அன்று உங்கள் ரயில் ரத்து செய்யப்பட்டது. பணம் திரும்பப் "
        "பெற அல்லது வேறு ரயிலைக் கண்டுபிடிக்க செயலியைத் திறக்கவும்.",
    },
}

_SMS_LIFTED: dict[str, dict[str, str]] = {
    PARK_CLOSURE: {
        "en": "CeylonGate: the park is open again on {date}. Your safari stands; nothing to do.",
        "si": "CeylonGate: {date} දින උද්‍යානය නැවත විවෘතයි. ඔබගේ සෆාරිය වලංගුයි; කළ යුතු කිසිවක් නැත.",
        "ta": "CeylonGate: {date} அன்று பூங்கா மீண்டும் திறக்கப்பட்டது. உங்கள் சஃபாரி "
        "செல்லுபடியாகும்; எதுவும் செய்ய வேண்டியதில்லை.",
    },
    TRAIN_CANCELLED: {
        "en": "CeylonGate: your train on {date} is running again. Your booking stands; "
        "nothing to do.",
        "si": "CeylonGate: {date} දින ඔබගේ දුම්රිය නැවත ධාවනය වේ. ඔබගේ වෙන්කිරීම වලංගුයි; කළ යුතු කිසිවක් නැත.",
        "ta": "CeylonGate: {date} அன்று உங்கள் ரயில் மீண்டும் இயங்குகிறது. உங்கள் முன்பதிவு "
        "செல்லுபடியாகும்; எதுவும் செய்ய வேண்டியதில்லை.",
    },
}

# A change to a train the citizen holds a seat on that leaves the booking standing: nothing to
# choose, so a note and a message, not a request. Each entry is (chat note, SMS).
_BOOKING_NOTICES: dict[str, dict[str, tuple[str, str]]] = {
    "delay": {
        "en": (
            "Train {target} on {date} is running about {minutes} minutes late{reason}. Your "
            "booking {ref} stands, so there is nothing you need to do. If the new time does "
            "not suit you, ask me here to cancel it or find another train.",
            "CeylonGate: your train {target} on {date} is running about {minutes} min late. "
            "Your booking stands.",
        ),
        "si": (
            "{date} දින {target} දුම්රිය මිනිත්තු {minutes}ක් පමණ ප්‍රමාදයි{reason}. ඔබගේ "
            "වෙන්කිරීම {ref} වලංගු බැවින් ඔබට කළ යුතු කිසිවක් නැත. නව වේලාව ඔබට නොගැළපේ නම්, "
            "එය අවලංගු කිරීමට හෝ වෙනත් දුම්රියක් සොයා ගැනීමට මෙහි මගෙන් අසන්න.",
            "CeylonGate: {date} දින ඔබගේ {target} දුම්රිය මිනිත්තු {minutes}ක් පමණ ප්‍රමාදයි. "
            "ඔබගේ වෙන්කිරීම වලංගුයි.",
        ),
        "ta": (
            "{date} அன்று {target} ரயில் சுமார் {minutes} நிமிடங்கள் தாமதமாக இயங்குகிறது"
            "{reason}. உங்கள் முன்பதிவு {ref} செல்லுபடியாகும், எனவே நீங்கள் எதுவும் செய்ய "
            "வேண்டியதில்லை. புதிய நேரம் உங்களுக்குப் பொருந்தவில்லை என்றால், அதை ரத்து செய்ய "
            "அல்லது வேறு ரயிலைக் கண்டுபிடிக்க இங்கே என்னிடம் கேளுங்கள்.",
            "CeylonGate: {date} அன்று உங்கள் {target} ரயில் சுமார் {minutes} நிமிடம் தாமதம். "
            "உங்கள் முன்பதிவு செல்லுபடியாகும்.",
        ),
    },
    "retime": {
        "en": (
            "Train {target} has a new timetable: it now leaves at {depart_time} and arrives at "
            "{arrive_time} (it was {was_depart_time} to {was_arrive_time}). Your booking {ref} "
            "on {date} stands at the new time. If that does not suit you, ask me here to cancel "
            "it or find another train.",
            "CeylonGate: train {target} on {date} now leaves at {depart_time} (was "
            "{was_depart_time}). Your booking stands.",
        ),
        "si": (
            "{target} දුම්රියට නව කාලසටහනක් ඇත: එය දැන් {depart_time} ට පිටත් වී {arrive_time} "
            "ට පැමිණේ (පෙර {was_depart_time} සිට {was_arrive_time} දක්වා). {date} දින ඔබගේ "
            "වෙන්කිරීම {ref} නව වේලාවට වලංගුයි. එය ඔබට නොගැළපේ නම්, අවලංගු කිරීමට හෝ වෙනත් "
            "දුම්රියක් සොයා ගැනීමට මෙහි මගෙන් අසන්න.",
            "CeylonGate: {date} දින {target} දුම්රිය දැන් {depart_time} ට පිටත් වේ (පෙර "
            "{was_depart_time}). ඔබගේ වෙන්කිරීම වලංගුයි.",
        ),
        "ta": (
            "{target} ரயிலுக்குப் புதிய நேர அட்டவணை: இப்போது {depart_time} மணிக்குப் புறப்பட்டு "
            "{arrive_time} மணிக்கு வந்தடையும் (முன்பு {was_depart_time} முதல் {was_arrive_time} "
            "வரை). {date} அன்று உங்கள் முன்பதிவு {ref} புதிய நேரத்தில் செல்லுபடியாகும். அது "
            "உங்களுக்குப் பொருந்தவில்லை என்றால், ரத்து செய்ய அல்லது வேறு ரயிலைக் கண்டுபிடிக்க "
            "இங்கே என்னிடம் கேளுங்கள்.",
            "CeylonGate: {date} அன்று {target} ரயில் இப்போது {depart_time} மணிக்குப் புறப்படும் "
            "(முன்பு {was_depart_time}). உங்கள் முன்பதிவு செல்லுபடியாகும்.",
        ),
    },
}


def booking_notice(which: str, language: str, data: dict[str, Any]) -> tuple[str, str]:
    """The chat note and SMS for a delay or a new timetable, in the citizen's language."""
    templates = _BOOKING_NOTICES[which]
    note, sms = templates.get(language, templates["en"])
    values = {
        "target": data.get("target", ""),
        "date": data.get("service_date", ""),
        "ref": data.get("ref", ""),
        "minutes": data.get("delay_minutes") or 0,
        "reason": f" ({data['reason']})" if data.get("reason") else "",
        "depart_time": data.get("depart_time", ""),
        "arrive_time": data.get("arrive_time", ""),
        "was_depart_time": data.get("was_depart_time", ""),
        "was_arrive_time": data.get("was_arrive_time", ""),
    }
    return note.format(**values), sms.format(**values)


# Notes for any kind of request, sent by the timers (`cg_portal.timers`).
_TIMER_NOTES: dict[str, dict[str, str]] = {
    "reminder": {
        "en": 'Reminder: "{title}" is still waiting for your answer. It closes on {until} if '
        "we do not hear from you.",
        "si": 'මතක් කිරීම: "{title}" තවමත් ඔබගේ පිළිතුර බලාපොරොත්තුවෙන් සිටී. ඔබෙන් පිළිතුරක් '
        "නොලැබුණහොත් එය {until} දින වසා දැමේ.",
        "ta": 'நினைவூட்டல்: "{title}" இன்னும் உங்கள் பதிலுக்காகக் காத்திருக்கிறது. உங்களிடமிருந்து '
        "பதில் வராவிட்டால் அது {until} அன்று மூடப்படும்.",
    },
    "expired": {
        "en": '"{title}" has closed because we did not hear from you. You can ask again here '
        "at any time.",
        "si": 'ඔබෙන් පිළිතුරක් නොලැබුණු බැවින් "{title}" වසා දමන ලදී. ඔබට ඕනෑම වේලාවක මෙහි නැවත ඉල්ලිය හැක.',
        "ta": 'உங்களிடமிருந்து பதில் வராததால் "{title}" மூடப்பட்டது. எப்போது வேண்டுமானாலும் இங்கே மீண்டும் கேட்கலாம்.',
    },
}


def timer_note(task: CitizenTask, which: str, until: str = "") -> str:
    templates = _TIMER_NOTES[which]
    return templates.get(task.language, templates["en"]).format(title=task.title, until=until)


async def post_chat_note(task: CitizenTask, text: str, *, db: AsyncSession | None = None) -> None:
    """Write a note into the chat the request came from, or the citizen's latest chat."""
    await _post_note(task, text, db=db)


def sms_text(task: CitizenTask) -> str | None:
    """A short text for a disruption, or for its lifting, in the citizen's language."""
    templates = (_SMS_LIFTED if task.state == LIFTED else _SMS).get(task.kind)
    if templates is None:
        return None
    text = templates.get(task.language, templates["en"])
    return text.format(date=(task.detail or {}).get("date", ""))


async def withdraw_choices(db: AsyncSession, choice_ids: list[str]) -> None:
    """The citizen's choices for a request that no longer waits on them can no longer be
    confirmed."""
    if choice_ids:
        await db.execute(
            update(CitizenPendingAction)
            .where(
                CitizenPendingAction.id.in_(choice_ids),
                CitizenPendingAction.status == "pending",
            )
            .values(status="withdrawn", resolved_at=utcnow())
        )


_COUNTER_LABELS = {GROUP_PERMIT: "Group safari request", REFUND: "Closure refund"}
_COUNTER_DISRUPTIONS = {
    PARK_CLOSURE: "A safari booked at your counter was hit by a block closure",
    TRAIN_CANCELLED: "A train booked at your counter was cancelled",
}
_COUNTER_LIFTED = {
    PARK_CLOSURE: "The closure on a safari booked at your counter was lifted",
    TRAIN_CANCELLED: "A cancelled train booked at your counter runs again",
}


def counter_officer(staff_id: str | None) -> dict[str, str]:
    """The detail that marks a request as sent at a counter, naming the officer who helped."""
    return {"assisted_by": staff_id} if staff_id else {}


def tell_counter_officer(session: AsyncSession, task: CitizenTask) -> None:
    """A request sent at a counter: the officer who helped hears each officer decision on it, so
    they can answer when the citizen comes back. The citizen is told on their own channels."""
    staff_id = (task.detail or {}).get("assisted_by")
    if not staff_id:
        return
    if task.kind in _COUNTER_DISRUPTIONS and task.state == LIFTED:
        title = _COUNTER_LIFTED[task.kind]
        body = f"{task.title}. The booking stands and the citizen has been told."
    elif task.kind in _COUNTER_DISRUPTIONS:
        title = _COUNTER_DISRUPTIONS[task.kind]
        body = f"{task.title}. The citizen has been told and chooses what happens next."
    else:
        label = _COUNTER_LABELS.get(task.kind, "Counter request")
        state = task.state.replace("-", " ")
        message = f" {task.status_message}" if task.status_message else ""
        title = f"{label} you helped with: {state}"
        body = f"{task.title}.{message} The citizen has been told."
    session.add(
        StaffNotification(
            id=new_id("snt"),
            staff_id=str(staff_id),
            kind="counter_update",
            title=title[:200],
            body=body,
        )
    )


def waiting_on(state: str) -> str:
    if state in CLOSED_STATES:
        return "none"
    return "citizen" if state in WAITING_ON_CITIZEN else "officer"


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def note_text(task: CitizenTask) -> str | None:
    """The chat note for the request's current state, in the citizen's language."""
    templates = _NOTES.get((task.kind, task.state))
    if templates is None:
        return None
    detail = task.detail or {}
    language = task.language if task.language in templates else "en"
    options = _CLOSURE_OPTIONS[bool(detail.get("alternative_slot"))][language]
    values = {
        "date": detail.get("date", ""),
        "jeeps": detail.get("jeeps", ""),
        "start_time": detail.get("start_time") or "",
        "permits": ", ".join(detail.get("permit_nos") or []) or "-",
        "permit_no": detail.get("permit_no", ""),
        "target": detail.get("target", ""),
        "reason": f" ({detail['reason']})" if detail.get("reason") else "",
        "options": options,
    }
    return templates[language].format(**values)


@asynccontextmanager
async def _db_scope(db: AsyncSession | None) -> AsyncIterator[tuple[AsyncSession, bool]]:
    if db is not None:
        yield db, False
        return
    async with get_database().session() as session:
        yield session, True


async def _post_note(
    task: CitizenTask, text: str | None = None, *, db: AsyncSession | None = None
) -> None:
    """Write the note into the chat the request came from, or the citizen's latest chat."""
    text = text or note_text(task)
    if text is None:
        return
    await _write_note(task.user_ref, text, task.origin_session_id, db=db)


async def post_note_to_latest_chat(
    owner_ref: str, text: str, *, db: AsyncSession | None = None
) -> None:
    """Write a note into the citizen's latest chat, for news with no request behind it (a late
    train, a new timetable). A citizen with no chat gets the message only."""
    await _write_note(owner_ref, text, None, db=db)


async def _write_note(
    owner_ref: str, text: str, session_id: str | None, *, db: AsyncSession | None = None
) -> None:
    async with _db_scope(db) as (session, should_commit):
        session_row = None
        if session_id:
            session_row = await session.get(CitizenSession, session_id)
        if session_row is None:
            session_row = await session.scalar(
                select(CitizenSession)
                .where(CitizenSession.user_ref == owner_ref)
                .order_by(CitizenSession.last_seen_at.desc())
                .limit(1)
            )
        if session_row is None:
            return
        session.add(CitizenMessage(session_id=session_row.id, role="system", content=text))
        if should_commit:
            await session.commit()
        else:
            await session.flush()


async def open_request(
    *,
    owner_ref: str,
    kind: str,
    external_ref: str,
    title: str,
    detail: dict[str, Any],
    state: str,
    status_message: str = "",
    session_id: str | None = None,
    language: str = "en",
    unread: bool = False,
    db: AsyncSession | None = None,
) -> CitizenTask:
    """Record a request the citizen just sent; note it in the chat it was sent from."""
    now = utcnow()
    async with _db_scope(db) as (session, should_commit):
        task = await session.scalar(
            select(CitizenTask).where(
                CitizenTask.kind == kind, CitizenTask.external_ref == external_ref
            )
        )
        if task is None:
            task = CitizenTask(
                id=new_id("creq"),
                user_ref=owner_ref,
                kind=kind,
                external_ref=external_ref,
                created_at=now,
            )
            session.add(task)
        task.title = title
        task.detail = {**(task.detail or {}), **detail}
        task.state = state
        task.waiting_on = waiting_on(state)
        task.status_message = status_message
        task.origin_session_id = session_id or task.origin_session_id
        task.language = language
        task.unread = task.unread or unread
        task.updated_at = now
        task.closed_at = now if state in CLOSED_STATES else None
        if should_commit:
            await session.commit()
        else:
            await session.flush()
    # Sent from a chat: say so there. Sent from a form: the request list shows it.
    if session_id:
        await _post_note(task, db=db)
    return task


async def apply_update(
    *,
    kind: str,
    external_ref: str,
    state: str,
    status_message: str = "",
    detail: dict[str, Any] | None = None,
    from_citizen: bool = False,
    session_id: str | None = None,
    db: AsyncSession | None = None,
) -> CitizenTask | None:
    """Apply a change to a request. A change an officer made is marked unread and noted in the
    citizen's chat; the same state arriving again changes nothing."""
    now = utcnow()
    async with _db_scope(db) as (session, should_commit):
        task = await session.scalar(
            select(CitizenTask).where(
                CitizenTask.kind == kind, CitizenTask.external_ref == external_ref
            )
        )
        if task is None:
            return None
        if task.state in CLOSED_STATES and not from_citizen:
            return task
        new_detail = {**(task.detail or {}), **(detail or {})}
        session_change = bool(session_id and not task.origin_session_id)
        if task.state == state and task.detail == new_detail and not session_change:
            return task
        changed_state = task.state != state
        left_citizen = task.waiting_on == "citizen" and waiting_on(state) != "citizen"
        task.state = state
        task.waiting_on = waiting_on(state)
        task.detail = new_detail
        task.status_message = status_message or task.status_message
        if session_change:
            task.origin_session_id = session_id
        task.updated_at = now
        task.closed_at = (task.closed_at or now) if state in CLOSED_STATES else None
        task.unread = task.unread or not from_citizen
        if left_citizen:
            await withdraw_choices(session, new_detail.get("choices") or [])
            task.detail = {key: value for key, value in new_detail.items() if key != "choices"}
        if changed_state and not from_citizen:
            tell_counter_officer(session, task)
        if should_commit:
            await session.commit()
        else:
            await session.flush()
    if changed_state and not from_citizen:
        await _post_note(task, db=db)
    return task


async def request_by_ref(
    kind: str, external_ref: str, *, db: AsyncSession | None = None
) -> CitizenTask | None:
    """A request by its kind and the reference of what it is about."""
    async with _db_scope(db) as (session, _):
        return await session.scalar(
            select(CitizenTask).where(
                CitizenTask.kind == kind, CitizenTask.external_ref == external_ref
            )
        )


async def list_requests(
    owner_ref: str, *, recently_closed_days: int = RECENTLY_CLOSED_DAYS
) -> list[CitizenTask]:
    """Open requests and those closed recently, newest change first."""
    since = utcnow() - timedelta(days=recently_closed_days)
    async with get_database().session() as db:
        rows = await db.scalars(
            select(CitizenTask)
            .where(
                CitizenTask.user_ref == owner_ref,
                or_(CitizenTask.closed_at.is_(None), CitizenTask.closed_at >= since),
            )
            .order_by(CitizenTask.updated_at.desc())
        )
        return list(rows)


async def requests_by_ref(owner_ref: str, kind: str) -> dict[str, CitizenTask]:
    """Every request of one kind this citizen has, by its reference."""
    async with get_database().session() as db:
        rows = await db.scalars(
            select(CitizenTask).where(CitizenTask.user_ref == owner_ref, CitizenTask.kind == kind)
        )
        return {row.external_ref: row for row in rows}


async def find_request(owner_ref: str, ref: str) -> CitizenTask | None:
    """A request of this citizen by its reference (task ID, refund ID) or its own ID."""
    async with get_database().session() as db:
        return await db.scalar(
            select(CitizenTask).where(
                CitizenTask.user_ref == owner_ref,
                or_(CitizenTask.external_ref == ref, CitizenTask.id == ref),
            )
        )


async def mark_read(owner_ref: str) -> None:
    async with get_database().session() as db:
        await db.execute(
            update(CitizenTask)
            .where(CitizenTask.user_ref == owner_ref, CitizenTask.unread.is_(True))
            .values(unread=False)
        )
        await db.commit()


def request_view(task: CitizenTask) -> dict[str, Any]:
    return {
        "id": task.id,
        "kind": task.kind,
        "ref": task.external_ref,
        "title": task.title,
        "state": task.state,
        "waiting_on": task.waiting_on,
        "status_message": task.status_message,
        "detail": task.detail,
        "note": note_text(task),
        "unread": task.unread,
        "chat_id": task.origin_session_id,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "closed_at": task.closed_at,
    }


def format_requests(tasks: list[CitizenTask], now: datetime | None = None) -> str:
    """The requests block of the assistant's context: what is open, who it waits on, since when."""
    if not tasks:
        return "Requests: none open."
    moment = now or utcnow()
    lines = ["Requests (current record from the government systems; never guess beyond it):"]
    for task in tasks[:8]:
        since = _aware(task.updated_at)
        days = (moment - since).days
        age = "today" if days == 0 else f"{days} day(s) ago"
        status = "closed" if task.closed_at else f"waiting on {task.waiting_on}"
        detail = ", ".join(
            f"{key}={value}"
            for key, value in (task.detail or {}).items()
            if value not in (None, "", [])
        )
        lines.append(
            f"- ref={task.external_ref} kind={task.kind} state={task.state} ({status}, "
            f"last change {since.date().isoformat()}, {age}) {task.title}"
            + (f" [{detail}]" if detail else "")
            + (f' note="{task.status_message}"' if task.status_message else "")
        )
    return "\n".join(lines)
