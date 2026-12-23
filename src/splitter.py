from langchain_text_splitters import RecursiveCharacterTextSplitter

def split_documents(document):
    text_splitter = RecursiveCharacterTextSplitter(
        separators = ["\n\n", "\n", " ", "", "."],
        chunk_size = 1000,
        chunk_overlap = 200
    )

    chunks = text_splitter.split_documents(document)
    print(len(chunks))
    return chunks
