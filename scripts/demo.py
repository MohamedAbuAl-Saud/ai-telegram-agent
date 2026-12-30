from agent.models import Message


def run_transcript(app, user_id=555001, text="What time is it right now?"):
    turn = app.agent.run(user_id, text)
    print("=" * 68)
    print("AI TELEGRAM AGENT - OFFLINE TURN (scripted model, real tool loop)")
    print("=" * 68)
    print(f"user  > {text}")
    step = 0
    for message in turn.transcript:
        if message.role == "assistant" and message.tool_calls:
            for call in message.tool_calls:
                step += 1
                print(f"step {step}: model -> tool {call.name}({call.arguments})")
        if message.role == "tool":
            body = message.content.replace("\n", " ")
            print(f"        tool  -> {message.tool_name}: {body[:160]}")
    print(f"bot   > {turn.reply}")
    print(f"steps={turn.steps} tools_used={len(turn.tool_results)} stop={turn.stopped_reason}")
    print(f"memory messages stored for user {user_id}: {app.memory.message_count(user_id)}")
    status = app.quota.status(user_id)
    print(f"quota: {status.summary()}")
    return turn
