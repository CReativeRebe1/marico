"""A retailer played by the model, so the Lab exercises the real agent end to end."""

END = "[END]"


class SimulatedRetailer:
    def __init__(self, llm, shop: str, language: str, persona: str):
        self.chat = llm.new_chat(
            f"You are role-playing the shopkeeper of '{shop}' on a phone call with a sales agent. "
            f"You speak {language} in native script, with product names in English, unless your goal says otherwise. "
            f"Reply with ONE short spoken line, never as the agent. Confirm you are that shop unless your goal says otherwise.\n"
            f"Your goal: {persona}\n"
            f"Never reply {END} while the agent is still asking you something, reading back an order or waiting for your confirmation. "
            f"Reply {END} only after the agent has confirmed the order or said goodbye.", [])

    def say(self, agent_line: str) -> str | None:
        for _ in range(3):
            text = self.chat.send_user(f"Agent: {agent_line}").text
            if text:
                return None if END in text else text
        # An empty reply is a simulator fault, not the end of the call.
        raise RuntimeError("the simulated retailer returned nothing")
