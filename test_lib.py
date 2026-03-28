import livekit.agents as agents
from livekit.plugins import google
import typing

print(f"LiveKit Agents version: {agents.__version__}")
print(f"Available in agents: {[a for a in dir(agents) if not a.startswith('_')]}")

try:
    from livekit.agents import multimodal
    print("livekit.agents.multimodal exists")
except ImportError:
    print("livekit.agents.multimodal MISSING")

try:
    from livekit.agents import voice_pipeline
    print("livekit.agents.voice_pipeline exists")
except ImportError:
    print("livekit.agents.voice_pipeline MISSING")

try:
    print(f"AgentSession: {agents.AgentSession}")
except AttributeError:
    print("AgentSession MISSING")

print(f"Google RealtimeModel: {google.RealtimeModel}")
