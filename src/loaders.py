from langchain_community.document_loaders import PyPDFLoader

loader = PyPDFLoader("data/01_Insurance_Fundamentals.pdf")
data = loader.load()

print(data)