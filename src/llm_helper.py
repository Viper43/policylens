import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()

llm = ChatGroq(
    model=os.getenv("OPEN_AI_MODEL"),
    groq_api_key=os.getenv("GROQ_TOKEN"),
    temperature=0.7
)

if __name__ == "__main__":
    response = llm.invoke("all popular soft drinks in india")
    print(response.content)