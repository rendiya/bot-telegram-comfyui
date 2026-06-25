import aiohttp
import asyncio
import json
import os
import random
import logging
from config import COMFYUI_BASE_URL, COMFYUI_OUTPUT_DIR, IMAGE_GENERATION_TIMEOUT

logger = logging.getLogger(__name__)

DEFAULT_WIDTH = 1024
DEFAULT_HEIGHT = 1024
DEFAULT_NEGATIVE = "nsfw, nude, naked, nipples, pussy, worst quality, low quality, score_1, score_2, score_3, blurry, jpeg artifacts, sepia, bad anatomy, bad hands, bad proportions, deformed, mutated, extra limbs, missing limbs, text, watermark, signature, username"

async def generate_image(
    positive_prompt: str,
    negative_prompt: str = DEFAULT_NEGATIVE,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    seed: int = -1
) -> str:
    """Generate image via ComfyUI API and return file path."""
    workflow_path = os.path.join("workflows", "anima_preview.json")
    
    try:
        with open(workflow_path, "r", encoding="utf-8") as f:
            workflow = json.load(f)
    except FileNotFoundError:
        logger.error("Workflow file workflows/anima_preview.json tidak ditemukan!")
        raise Exception("Workflow template not found")

    # Validasi jika file tersimpan dalam format UI biasa, bukan API format
    if "nodes" in workflow and "links" in workflow:
        logger.error("SALAH FORMAT WORKFLOW! File anima_preview.json tersimpan dalam 'UI Format'. Silakan gunakan tombol 'Save (API Format)' di ComfyUI.")
        raise ValueError("Workflow is in UI format. Please save it using 'Save (API Format)' in ComfyUI.")

    if seed == -1:
        seed = random.randint(1, 999999999999999)

    # Inject variables dynamically based on TASK.md Node references
    try:
        # Inject Safety & Quality Tags (Anatomy & Remove Watermark)
        if "masterpiece" not in positive_prompt.lower():
            positive_prompt = f"masterpiece, best quality, perfect anatomy, {positive_prompt}"
        elif "perfect anatomy" not in positive_prompt.lower():
            positive_prompt = f"perfect anatomy, {positive_prompt}"

        # Standard API format
        if "inputs" in workflow["11"]:
            workflow["11"]["inputs"]["text"] = positive_prompt
            workflow["12"]["inputs"]["text"] = negative_prompt
            workflow["19"]["inputs"]["seed"] = seed
            workflow["28"]["inputs"]["width"] = width
            workflow["28"]["inputs"]["height"] = height
        # UI JSON format fallback
        elif "widgets_values" in workflow["11"]:
            workflow["11"]["widgets_values"][0] = positive_prompt
            workflow["12"]["widgets_values"][0] = negative_prompt
            workflow["19"]["widgets_values"][0] = seed
            workflow["28"]["widgets_values"][0] = width
            workflow["28"]["widgets_values"][1] = height
    except KeyError as e:
        logger.warning(f"Could not inject prompt variables cleanly, node mismatch: {e}")

    url = f"{COMFYUI_BASE_URL.rstrip('/')}/prompt"
    payload = {"prompt": workflow}
    
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload) as response:
            response.raise_for_status()
            data = await response.json()
            prompt_id = data.get("prompt_id")
            
        if not prompt_id:
            raise Exception("No prompt_id returned from ComfyUI")
            
        return await _wait_for_result(session, prompt_id, IMAGE_GENERATION_TIMEOUT)

async def free_comfyui_memory(session: aiohttp.ClientSession):
    """Force ComfyUI to release VRAM."""
    url = f"{COMFYUI_BASE_URL.rstrip('/')}/free"
    payload = {"unload_models": True, "free_memory": True}
    try:
        async with session.post(url, json=payload) as response:
            if response.status == 200:
                logger.info("ComfyUI VRAM cleared successfully.")
            else:
                logger.warning(f"Failed to clear ComfyUI VRAM, status: {response.status}")
    except Exception as e:
        logger.error(f"Error calling ComfyUI /free API: {e}")

async def _wait_for_result(session: aiohttp.ClientSession, prompt_id: str, timeout: int) -> str:
    """Poll ComfyUI for generation result."""
    start_time = asyncio.get_event_loop().time()
    history_url = f"{COMFYUI_BASE_URL.rstrip('/')}/history/{prompt_id}"
    
    while True:
        if asyncio.get_event_loop().time() - start_time > timeout:
            raise TimeoutError("ComfyUI image generation timeout")
            
        async with session.get(history_url) as response:
            response.raise_for_status()
            data = await response.json()
            
            if prompt_id in data:
                outputs = data[prompt_id].get("outputs", {})
                for node_id, node_output in outputs.items():
                    if "images" in node_output:
                        filename = node_output["images"][0]["filename"]
                        file_path = os.path.join(COMFYUI_OUTPUT_DIR, filename)
                        
                        # Hapus cache memori/VRAM dari ComfyUI agar Ollama bisa bernapas lega
                        await free_comfyui_memory(session)
                        
                        return file_path
                        
        await asyncio.sleep(2)
