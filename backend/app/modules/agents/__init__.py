"""AI sales agents (MVP): reply handling, scheduling drafts, per-lead decks.

All agent actions are written to ``agent_actions`` (append-only audit trail).
Anything that would contact a prospect is a draft that waits for human approval.
"""
