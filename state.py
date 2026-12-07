"""Graph state. MessagesState holds a list of messages with an append reducer."""
from langgraph.graph import MessagesState


class StudyState(MessagesState):
    """Extend here (e.g. subject, difficulty) if needed."""