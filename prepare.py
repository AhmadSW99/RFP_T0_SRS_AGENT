from pathlib import Path
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma
from langchain.schema import Document
from langchain_community.document_loaders import Docx2txtLoader  # Added for PDF loading
from dotenv import load_dotenv
load_dotenv()

IMAGE_RESOLUTION_SCALE = 2.0

def main():
    input_doc_path = "demo_rtl.docx"
    
    # Load and extract text from PDF
    loader = Docx2txtLoader(str(input_doc_path))
    documents = loader.load()
    
    # Combine all pages into a single text string
    full_text = "\n\n".join([doc.page_content for doc in documents])
    print(f"Loaded PDF with {len(documents)} pages")
    print(f"Total text length: {len(full_text)} characters")
    
    # Split the text content
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        separators=["\n\n", "\n", " ", ""]
    )
    chunks = splitter.split_text(full_text)  # Now using the extracted text
    print(f"Number of chunks: {len(chunks)}")
    print(f"First chunk preview: {chunks[0][:200]}...")

    # Convert chunks to Document objects for Chroma
    all_splits = [Document(page_content=chunk) for chunk in chunks]

    # Initialize embeddings
    embeddings = OpenAIEmbeddings(model="text-embedding-3-large")

    # Create vector store
    vector_store = Chroma(
        collection_name="srs_collection",  # MUST MATCH SRS.py
        embedding_function=embeddings,
        persist_directory="./srs_db",
    )
    
    # Add documents to vector store
    _ = vector_store.add_documents(documents=all_splits)
    
    # Test similarity search
    results = vector_store.similarity_search("how is daniel?")
    print(f"\nSearch results:")
    print(f"Found {len(results)} results")
    if results:
        print(f"Top result: {results[0].page_content[:300]}...")

if __name__ == "__main__":
    main()