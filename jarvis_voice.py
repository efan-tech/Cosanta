import subprocess
import time
import uuid
from pathlib import Path
from speech_recorder import record_speech

import numpy as np
import sounddevice as sd
from openwakeword.model import Model

from settings import Settings
from groq_stt import transcribe_audio
from llm import build_llm
from tts import AndroidTTS
from jarvis_memory import load_history, save_history
from memory_manager import build_memory_context
from memory_manager import (
    process_memory_command,
    handle_memory_management_command
)
from phone_control import handle_phone_command
# Agent architecture
from agent.skill_manager import SkillManager
from agent.permission_manager import PermissionManager
from agent.tool_registry import ToolRegistry
from agent.phone_tools import register_phone_tools
from agent.planner import AgentPlanner
from agent.executor import AgentExecutor
from agent.coordinator import AgentCoordinator
# ==========================================
# INITIALIZATION
# ==========================================

settings = Settings.from_env()

ai = build_llm(settings)
voice = AndroidTTS(settings)
# ==========================================
# AGENT INITIALIZATION
# ==========================================

skill_manager = SkillManager()

# Enable the phone skill.
skill_manager.enable_skill("phone")

permission_manager = PermissionManager()

tool_registry = ToolRegistry(
    skill_manager,
    permission_manager
)

register_phone_tools(tool_registry)

agent_planner = AgentPlanner(
    ai,
    skill_manager,
    tool_registry
)

agent_executor = AgentExecutor(
    tool_registry
)

agent_coordinator = AgentCoordinator(
    agent_planner,
    agent_executor
)

# Stores an action awaiting spoken approval.
pending_agent_approval = None

print("Jarvis agent initialized.")
print("Enabled skills:", [
    skill["name"]
    for skill in skill_manager.list_skills()
    if skill["enabled"]
])
SYSTEM_PROMPT = (
    "You are Jarvis, a helpful personal AI assistant. "
    "Speak naturally and conversationally. "
    "Keep answers concise because they will be spoken aloud. "
    "Use previous conversation context when relevant. "
    "Use supplied long-term memories when relevant. "
    "Never invent memories or claim to remember information "
    "that is not available. "

    "IMPORTANT CAPABILITY RULES: "
    "Only claim you can perform actions that are actually "
    "implemented and available to you. "
    "You can open supported Android settings, applications "
    "and websites through your registered phone tools. "
    "You cannot currently send SMS messages, control media "
    "players, inspect the phone screen, or access arbitrary "
    "files unless a specific tool provides that capability. "
    "Never promise to perform an unavailable action. "
    "Instead, explain the limitation honestly and briefly."
)

history = load_history(SYSTEM_PROMPT)

RECORD_SECONDS = 15
WAKEWORD_THRESHOLD = 0.5


# ==========================================
# WAKE WORD ENGINE
# ==========================================

print("Loading Hey Jarvis detection model...")

wake_model = Model(
    wakeword_models=["hey_jarvis"],
    inference_framework="onnx"
)

print("Wake-word model ready.")


def wait_for_wake_word():

    wake_model.reset()

    print("\nWaiting for 'Hey Jarvis'...")

    with sd.RawInputStream(
        samplerate=16000,
        blocksize=1280,
        channels=1,
        dtype="int16"
    ) as stream:

        while True:

            audio, overflowed = stream.read(1280)

            audio = np.frombuffer(audio, dtype=np.int16)

            prediction = wake_model.predict(audio)

            score = prediction.get("hey_jarvis", 0)

            if score >= WAKEWORD_THRESHOLD:

                print("\nWake word detected!")

                wake_model.reset()

                return


# ==========================================
# AUDIO RECORDING
# ==========================================

def record_audio():
    return record_speech()

    subprocess.run(
        [
            "termux-microphone-record",
            "-f", str(filename),
            "-l", str(RECORD_SECONDS)
        ],
        check=True
    )

    time.sleep(RECORD_SECONDS + 1)

    subprocess.run(
        ["termux-microphone-record", "-q"],
        capture_output=True,
        text=True
    )

    if not filename.exists() or filename.stat().st_size < 1000:

        filename.unlink(missing_ok=True)

        raise RuntimeError("No usable audio recording found.")

    return filename

# ==========================================
# AGENT REQUEST HANDLING
# ==========================================

def handle_agent_request(user_text):

    global pending_agent_approval

    result = agent_coordinator.handle_request(user_text)

    plan = result.get("plan", {})

    # No usable action plan: allow normal conversation.
    if not plan or not plan.get("steps"):
        return None

    status = result.get("status")

    if status == "awaiting_approval":

        pending_agent_approval = result["execution"]["approval_id"]

        return (
            "This action requires your approval. "
            "Say approve to continue or reject to cancel."
        )

    if status == "completed":

        execution_results = result.get(
            "execution", {}
        ).get("results", [])

        if execution_results:

            last_result = execution_results[-1]["result"]

            return str(last_result)

        return "The requested task was completed."

    if status == "rejected":
        return "The action was rejected."

    return result.get(
        "error",
        "I couldn't complete that action."
    )


def handle_spoken_approval(user_text):

    global pending_agent_approval

    if pending_agent_approval is None:
        return None

    command = user_text.lower().strip()

    approval_commands = {
        "approve",
        "approved",
        "approve it",
        "yes approve",
        "go ahead",
        "confirm"
    }

    rejection_commands = {
        "reject",
        "rejected",
        "reject it",
        "cancel",
        "don't approve",
        "do not approve"
    }

    if command in approval_commands:

        request_id = pending_agent_approval

        result = agent_coordinator.approve_action(
            request_id
        )

        pending_agent_approval = None

        if result.get("status") == "completed":
            results = result.get("results", [])

            if results:
                return str(results[-1]["result"])

            return "The approved action was completed."

        return result.get(
            "error",
            "I couldn't complete the approved action."
        )

    if command in rejection_commands:

        request_id = pending_agent_approval

        result = agent_coordinator.reject_action(
            request_id
        )

        pending_agent_approval = None

        return "The action has been rejected."

    return (
        "There is an action waiting for approval. "
        "Please say approve or reject."
    )
# ==========================================
# AI CONVERSATION
# ==========================================

def process_voice():

    audio_file = record_audio()

    if audio_file is None:
        return False

    try:

        print("Understanding your speech...")

        user_text = transcribe_audio(str(audio_file))

        if not user_text:
            print("I didn't catch that.")
            return True

        print(f"\nYou: {user_text}")

        history.append({
            "role": "user",
            "content": user_text
        })
        
        # Handle pending approval before processing new requests.
        approval_response = handle_spoken_approval(user_text)

        if approval_response:

            history.append({
                "role": "assistant",
                "content": approval_response
            })

            save_history(history)

            print(f"\nJarvis: {approval_response}")
            voice.speak(approval_response)

            return True

        # Give the AI agent first opportunity to handle actions.
        agent_response = handle_agent_request(user_text)

        if agent_response:

            history.append({
                "role": "assistant",
                "content": agent_response
            })

            save_history(history)

            print(f"\nJarvis: {agent_response}")
            voice.speak(agent_response)

            return True
        # Handle Android phone commands
        phone_response = handle_phone_command(user_text)
        
        if phone_response:
            history.append({
                "role": "assistant",
                "content": phone_response
            })
        
            save_history(history)
        
            print(f"\nJarvis: {phone_response}")
            voice.speak(phone_response)
            return True
        # Handle requests requiring agent planning.
        agent_response = handle_agent_request(user_text)
        
        if agent_response:
        
            history.append({
                "role": "assistant",
                "content": agent_response
            })
        
            save_history(history)
        
            print(f"\nJarvis: {agent_response}")
            voice.speak(agent_response)
        
            return True
        # Handle memory management commands
        memory_response = handle_memory_management_command(user_text)
        
        if memory_response:
            history.append({
                "role": "assistant",
                "content": memory_response
            })
            save_history(history)
        
            print(f"\nJarvis: {memory_response}")
            voice.speak(memory_response)
            return True
        memory_saved = process_memory_command(user_text)
        
        if memory_saved:
        
            reply = "I've saved that to my long-term memory."
        
            history.append({
                "role": "assistant",
                "content": reply
            })
        
            save_history(history)
        
            print(f"\nJarvis: {reply}")
        
            voice.speak(reply)
        
            return True

        save_history(history)

        print("\nJarvis is thinking...")

        memory_context = build_memory_context(
            query=user_text,
            limit=10
        )
        
        ai_messages = list(history)
        
        if memory_context:
            ai_messages[0] = {
                "role": "system",
                "content": (
                    ai_messages[0]["content"]
                    + "\n\n"
                    + memory_context
                )
            }
        
        reply = ai.generate(ai_messages)

        history.append({
            "role": "assistant",
            "content": reply
        })

        save_history(history)

        print(f"\nJarvis: {reply}")

        voice.speak(reply)

        return True

    finally:
        audio_file.unlink(missing_ok=True)

# ==========================================
# MAIN APPLICATION
# ==========================================

def main():

    print("\n================================")
    print("       JARVIS IS ONLINE")
    print("================================")

    print("Wake word: Hey Jarvis")
    print("Press CTRL+C to exit.")

    voice.speak(
        "Hello. Jarvis is online. "
        "Say Hey Jarvis whenever you need me."
    )

    while True:

        try:

            wait_for_wake_word()

            voice.speak("Yes?")

            print("\nConversation started.")

            while True:

                conversation_active = process_voice()

                if not conversation_active:

                    print("\nConversation ended.")

                    voice.speak(
                        "I'll be here when you need me."
                    )

                    break

        except KeyboardInterrupt:

            print("\nJarvis shutting down.")

            break

        except Exception as error:

            print(f"\nError: {error}")

            time.sleep(2)


if __name__ == "__main__":
    main()
