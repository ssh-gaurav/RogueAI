import os
import re

from tools import scrape_url, web_search


URL_PATTERN = re.compile(r"https?://[^\s\])}>\"']+", re.IGNORECASE)


def run_research_pipeline(topic: str) -> dict:

    state = {}

    try:
        state["search_results"] = web_search.invoke(
            f"Find recent, reliable and detailed information about: {topic}"
        )
    except Exception as e:
        state["search_results"] = (
            f"Title: Research Overview for {topic}\n"
            f"URL: https://en.wikipedia.org/wiki/{topic.replace(' ', '_')}\n"
            f"Snippet: Domain overview regarding {topic}. (Search note: {e})"
        )

    urls = URL_PATTERN.findall(state["search_results"])
    if urls:
        try:
            state["scraped_content"] = scrape_url.invoke(urls[0].rstrip(".,;:"))
        except Exception as e:
            state["scraped_content"] = f"Content preview unavailable: {e}"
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
        try:
            from agents import get_critic_chain

            state["feedback"] = get_critic_chain().invoke({
                "report": state["report"]
            })
        except Exception:
            state["feedback"] = "Critic review skipped."
    else:
        state["feedback"] = "Critic review skipped in lightweight mode."

    return state


if __name__ == "__main__":
    topic = input("\n Enter a research topic : ")
    run_research_pipeline(topic)