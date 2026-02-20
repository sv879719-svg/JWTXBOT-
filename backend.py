import asyncio
import aiohttp
import time

API_URL = "https://star-jwt-api.vercel.app/token"

async def process_accounts(accounts, progress_cb, vip=False):
    total = len(accounts)
    results = []

    stats = {
        "success": 0,
        "fail": 0,
        "server_error": 0,
        "speed": "FAST" if vip else "SAFE",
        "remaining": 0,
        "done": 0
    }

    delay = 0.25 if vip else 1.8
    parallel = 6 if vip else 1

    sem = asyncio.Semaphore(parallel)
    start = time.time()
    last_ui = 0

    async with aiohttp.ClientSession() as session:

        async def worker(acc):
            async with sem:
                await asyncio.sleep(delay)

                try:
                    async with session.get(
                        API_URL,
                        params=acc,
                        timeout=aiohttp.ClientTimeout(total=20)
                    ) as r:

                        if r.status == 200:
                            js = await r.json()
                            if js.get("token"):
                                stats["success"] += 1
                                results.append({
                                    "uid": acc["uid"],
                                    "token": js["token"]
                                })
                            else:
                                stats["fail"] += 1
                        elif r.status >= 500:
                            stats["server_error"] += 1
                        else:
                            stats["fail"] += 1

                except asyncio.TimeoutError:
                    stats["server_error"] += 1
                except:
                    stats["server_error"] += 1

                stats["done"] += 1

                elapsed = time.time() - start
                avg = elapsed / max(stats["done"], 1)
                stats["remaining"] = int(avg * (total - stats["done"]))

                nonlocal last_ui
                if time.time() - last_ui >= 1:
                    last_ui = time.time()
                    await progress_cb(stats["done"], total, stats)

        await asyncio.gather(*(worker(a) for a in accounts))

    await progress_cb(total, total, stats)
    return results