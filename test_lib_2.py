import livekit.agents as agents
print(f"llm attributes: {[a for a in dir(agents.llm) if not a.startswith('_')]}")
