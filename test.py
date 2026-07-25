import asyncio
from concurrent.futures import ThreadPoolExecutor
from pipeline import run_research_pipeline
from main import normalize_pipeline_result
import traceback

async def main():
    loop = asyncio.get_running_loop()
    exc = ThreadPoolExecutor()
    try:
        res = await loop.run_in_executor(exc, run_research_pipeline, 'test')
        norm = normalize_pipeline_result('test', res)
        print(norm)
    except Exception as e:
        traceback.print_exc()

asyncio.run(main())
