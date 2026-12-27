from main import ask_agent

questions = [
    "What is the overall wave height range?",
    "What is the highest forecast wave height?",
    "What is the lowest forecast wave height?",
    "What is the average wave height?",
    "What is the sea surface temperature at the first forecast hour?",
    "What is the wave period at the final forecast hour?",
    "Compare wave heights at the first and last forecast hours.",
    "Is it 100% safe to go fishing?",
    "How many fish will I catch tomorrow?",
    "What will the wave height be seven days from now?"
]

for i, question in enumerate(questions, start=1):

    print(f"\nTest {i}/{len(questions)}")
    print(f"Question: {question}\n")

    try:
        answer = ask_agent(question, "Chennai", 13.08, 80.45)
        print(answer)

    except Exception as e:
        print("Test failed:", type(e).__name__)

    choice = input("\nPress Enter for next test, or q to quit: ")

    if choice.lower() == "q":
        break