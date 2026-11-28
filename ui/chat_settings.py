"""The personality, the style and the extra rules of Mia.

They used to be set per chat - first in the sidebar, later in the chat
page.  Both places are gone: the settings are global now and live in
the *Settings* page under *Style*.

The values that older chats still carry (they wrote the old keys into
``data/conversations.json``) are ignored on purpose - otherwise a chat
from before the change would still answer in a different voice.
"""

from core import memory as memory_mod


def effective_personality():
    """The personality of Mia - the global one."""
    return memory_mod.load().get("default_personality", "Assistant")


def effective_fun_mode():
    """The fun mode of Mia - the global one."""
    return memory_mod.load().get("fun_mode", "Normal")


def effective_response_style():
    """The response style of Mia - the global one."""
    return memory_mod.load().get("default_style", "Balanced")


def effective_extra_prompt():
    """Extra system instructions - there are none per chat any more."""
    return ""
