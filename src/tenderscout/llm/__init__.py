"""Claude: one client interface with two implementations, and the queue of checkpointed tasks
(blueprint §5.4, §5.4.1, ADR 0012).

Pipeline code registers a `TaskKind` (kinds.py), calls `enqueue()` (queue.py) and reads the saved
`llm_task.output`. Only the runner calls a client, so every call has a row, a budget check and a
fresh session. Nothing is imported here: the settings load before Django's models are ready.
"""
