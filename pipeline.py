import os
import re

from tools import scrape_url, web_search


URL_PATTERN = re.compile(r"https?://[^\s\])}>\"']+", re.IGNORECASE)


def run_research_pipeline(topic: str) -> dict:

    state = {}

    state["search_results"] = web_search.invoke(
        f"Find recent, reliable and detailed information about: {topic}"
    )

    urls = URL_PATTERN.findall(state["search_results"])
    if urls:
        state["scraped_content"] = scrape_url.invoke(urls[0].rstrip(".,;:"))

    else:
        state["scraped_content"] = "No URL was found in the search results."

    research_combined = (
        f"SEARCH RESULTS : \n {state['search_results'][:2500]} \n\n"
        f"DETAILED SCRAPED CONTENT : \n {state['scraped_content'][:3500]}"
    )

    from agents import get_writer_chain

    state["report"] = get_writer_chain().invoke({
        "topic": topic,
        "research": research_combined
    })

    if os.getenv("ENABLE_RESEARCH_CRITIC", "false").lower() == "true":
        from agents import get_critic_chain

        state["feedback"] = get_critic_chain().invoke({
            "report": state["report"]
        })
    else:
        state["feedback"] = "Critic review skipped in lightweight mode."

    return state


if __name__ == "__main__":
    topic = input("\n Enter a research topic : ")
    run_research_pipeline(topic)