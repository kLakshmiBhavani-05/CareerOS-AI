"""Export all ORM models for Alembic and metadata discovery."""

from backend.app.models.agent import AgentExecutionLog, AgentMemory, Conversation, ConversationMessage
from backend.app.models.evaluation import EvaluationDataset, EvaluationResult
from backend.app.models.interaction import JobFeedback, RecommendationHistory, SavedJob
from backend.app.models.job import Job, JobEmbedding, JobSkill
from backend.app.models.user import CandidateProfile, CandidateSkill, CareerPreference, User

__all__ = [
    "User",
    "CandidateProfile",
    "CandidateSkill",
    "CareerPreference",
    "Job",
    "JobSkill",
    "JobEmbedding",
    "Conversation",
    "ConversationMessage",
    "AgentMemory",
    "AgentExecutionLog",
    "SavedJob",
    "JobFeedback",
    "RecommendationHistory",
    "EvaluationDataset",
    "EvaluationResult",
]
