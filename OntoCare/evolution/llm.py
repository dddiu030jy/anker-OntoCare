"""Call a frozen model through an OpenAI-compatible API. The weights never change, as in the DGM.

Experiments spend real money, so nothing here has a default. Configure either the environment variables
EVOLUTION_BASE_URL, EVOLUTION_API_KEY and EVOLUTION_MODEL, or the git-ignored file evolution/llm_config.json
(see llm_config.example.json). Optional per-role models: generator (writes customer replies, should be the
production model), judge (grades replies), improver (proposes changes). Unset roles fall back to "model".
"""
import json
import os
import threading
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

CONFIG = Path(__file__).parent / 'llm_config.json'
USAGE = defaultdict(lambda: {'calls': 0, 'prompt_tokens': 0, 'completion_tokens': 0})  # per model, real calls only
_usage_lock = threading.Lock()


def settings():
    file = json.loads(CONFIG.read_text(encoding='utf-8')) if CONFIG.exists() else {}
    base = os.getenv('EVOLUTION_BASE_URL') or file.get('base_url')
    key = os.getenv('EVOLUTION_API_KEY') or file.get('api_key')
    model = os.getenv('EVOLUTION_MODEL') or file.get('model')
    if not base or not key or not model:
        raise SystemExit('Configure evolution/llm_config.json (see llm_config.example.json) or EVOLUTION_* before running an experiment.')
    roles = {role: file.get(role + '_model') or model for role in ('generator', 'judge', 'improver')}
    return base, key, model, roles


def complete(system, user, model=None, timeout=420, retries=1, role=None, temperature=0.3):
    """Return (text, cost_usd, seconds). Cost is reported as 0 because the API does not return it."""
    base, key, default, roles = settings()
    model = model or roles.get(role) or default
    payload = {'model': model, 'temperature': temperature,
               'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]}
    if 'deepseek' in model.lower() and role in ('generator', 'judge'):
        payload['thinking'] = {'type': 'disabled'}  # as the service calls it (app.call_llm); the improver may think
    body = json.dumps(payload).encode()
    last = 'no attempt'
    for attempt in range(retries + 1):
        started = time.time()
        request = urllib.request.Request(base.rstrip('/') + '/chat/completions', data=body, headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = json.loads(response.read())
            text = data['choices'][0]['message']['content']
            usage = data.get('usage') or {}
            with _usage_lock:
                USAGE[model]['calls'] += 1
                USAGE[model]['prompt_tokens'] += usage.get('prompt_tokens') or 0
                USAGE[model]['completion_tokens'] += usage.get('completion_tokens') or 0
            return text, 0.0, time.time() - started
        except (OSError, ValueError, KeyError, IndexError) as error:
            last = f'{type(error).__name__}: {error}'[:300]
            time.sleep(2 * (attempt + 1))
    raise RuntimeError('model call failed: ' + last)
