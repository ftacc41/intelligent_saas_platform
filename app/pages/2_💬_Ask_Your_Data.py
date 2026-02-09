"""
Ask Your Data - Natural Language Q&A

RAG-powered Q&A interface for analytics questions.
"""

import sys
from pathlib import Path

import streamlit as st

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

st.set_page_config(
    page_title="Ask Your Data",
    page_icon="💬",
    layout="wide",
)


@st.cache_resource
def get_qa_chain():
    """Initialize the QA chain."""
    try:
        from rag_system.generation.qa_chain import AnalyticsQAChain

        return AnalyticsQAChain()
    except Exception as e:
        st.error(f"Error initializing QA system: {e}")
        return None


def render_example_questions():
    """Render example questions for users."""
    st.markdown("### 💡 Example Questions")

    examples = [
        "What is MRR and how is it calculated?",
        "Explain Net Revenue Retention",
        "What is the Quick Ratio?",
        "What does a high churn rate indicate?",
        "How is customer lifetime value calculated?",
        "What's the difference between gross and net revenue retention?",
        "What are the common causes of churn?",
        "Explain what NPS score means",
    ]

    cols = st.columns(2)
    for i, example in enumerate(examples):
        with cols[i % 2]:
            if st.button(example, key=f"example_{i}", use_container_width=True):
                st.session_state.user_question = example


def render_chat_interface():
    """Render the chat interface."""
    # Initialize chat history
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Display chat history
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

            if message["role"] == "assistant" and "sources" in message:
                with st.expander("📚 Sources"):
                    for source in message["sources"]:
                        st.markdown(f"- `{source['id']}` ({source['type']})")

    # Chat input
    prompt = st.chat_input("Ask a question about SaaS metrics...")

    # Handle example question button clicks
    if "user_question" in st.session_state and st.session_state.user_question:
        prompt = st.session_state.user_question
        st.session_state.user_question = None

    if prompt:
        # Add user message
        st.session_state.messages.append({"role": "user", "content": prompt})

        with st.chat_message("user"):
            st.markdown(prompt)

        # Generate response
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                qa_chain = get_qa_chain()

                if qa_chain is None:
                    response_text = (
                        "Sorry, the Q&A system is not available. "
                        "Please make sure the knowledge base is indexed."
                    )
                    sources = []
                else:
                    result = qa_chain.answer(prompt)
                    response_text = result["answer"]
                    sources = result["sources"]

                st.markdown(response_text)

                if sources:
                    with st.expander("📚 Sources"):
                        for source in sources:
                            st.markdown(f"- `{source['id']}` ({source['type']})")

        # Add assistant message
        st.session_state.messages.append(
            {"role": "assistant", "content": response_text, "sources": sources}
        )


def render_knowledge_base_status():
    """Show knowledge base status."""
    st.markdown("### 📊 Knowledge Base Status")

    try:
        from rag_system.indexing.index_builder import KnowledgeBaseIndexer

        indexer = KnowledgeBaseIndexer()
        indexer.initialize()

        count = indexer.collection.count()

        col1, col2 = st.columns(2)

        with col1:
            st.metric("Documents Indexed", count)

        with col2:
            # Check if Ollama is available
            try:
                import ollama

                models = ollama.list()
                model_names = [m["name"] for m in models.get("models", [])]
                if any("llama" in m.lower() for m in model_names):
                    st.metric("LLM Status", "✅ Available")
                else:
                    st.metric("LLM Status", "⚠️ No Llama model")
            except Exception:
                st.metric("LLM Status", "❌ Ollama not running")

    except Exception as e:
        st.warning(f"Could not check knowledge base status: {e}")


def main():
    """Main Q&A interface."""
    st.title("💬 Ask Your Data")
    st.markdown(
        "Ask questions about SaaS metrics and analytics in natural language."
    )

    # Sidebar
    with st.sidebar:
        st.markdown("## About")
        st.markdown(
            """
            This Q&A interface uses **RAG (Retrieval-Augmented Generation)** 
            to answer questions about SaaS metrics.
            
            **How it works:**
            1. Your question is embedded
            2. Relevant documents are retrieved
            3. An LLM generates an answer
            
            **For best results:**
            - Ask specific questions
            - Reference metric names
            - Ask about definitions or calculations
            """
        )

        st.markdown("---")
        render_knowledge_base_status()

        st.markdown("---")
        if st.button("🗑️ Clear Chat History"):
            st.session_state.messages = []
            st.rerun()

    # Main content
    render_example_questions()

    st.markdown("---")

    render_chat_interface()

    # Footer
    st.markdown("---")
    st.markdown(
        """
        <div style="text-align: center; color: #9ca3af; font-size: 0.875rem;">
        Powered by ChromaDB, Sentence Transformers, and Ollama
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
