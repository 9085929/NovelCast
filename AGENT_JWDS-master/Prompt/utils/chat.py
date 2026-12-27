import json
import sys
import os,re
from urllib.parse import urlsplit
sys.path.append(os.path.dirname(__file__))
import random
from openai import OpenAI
client = OpenAI(api_key="", base_url="https://api.deepseek.com")
client2= OpenAI(api_key="", base_url="https://chatapi.onechats.ai/v1/")
client_qwen = OpenAI(api_key="", base_url="https://dashscope.aliyuncs.com/compatible-mode/v1")


API_KEYS = [
    
]

def choose_api_key():

    client= OpenAI(api_key=" ", base_url="https://chatapi.onechats.ai/v1/")

    return client


def Deepseek_Generate(prompt_text,system_text):
    prompt_text = prompt_text.replace('\n\n', '\n')
    if system_text == '':
        response = client.chat.completions.create(
            # model="deepseek-chat",
            model="deepseek-reasoner",
            messages=[
                {"role": "system", "content": prompt_text},
            ],
            max_tokens=8192,
            stream=False,
            temperature=1.3
        )
    else:
        response = client.chat.completions.create(
            # model="deepseek-chat",
            model="deepseek-reasoner",
            messages=[
                {"role": "system", "content": system_text},
                {"role": "user", "content": prompt_text},
            ],
            max_tokens=8192,
            stream=False,
            temperature=1.3
        )
    result = response.choices[0].message.content
    result = result.replace('\n\n', '\n')
    return result


def QwenPLUS_Generate(prompt_text,system_text):
    prompt_text = prompt_text.replace('\n\n', '\n')
    if system_text == '':
        response = client_qwen.chat.completions.create(
            model="qwen-plus-1125",
            # model="qwen-max-0125",
            # model="deepseek-reasoner",
            messages=[
                {"role": "system", "content": prompt_text},
            ],
            max_tokens=8192,
            stream=False,
            temperature=1.3
        )
    else:
        response = client_qwen.chat.completions.create(
            model="qwen-plus-1220",
            # model="qwen-max-0125",
            # model="deepseek-reasoner",
            messages=[
                {"role": "system", "content": system_text},
                {"role": "user", "content": prompt_text},
            ],
            max_tokens=8192,
            stream=False,
            temperature=1.3
        )
    result = response.choices[0].message.content
    result = result.replace('\n\n', '\n')
    return result

def QwenPLUS_Generate_JSON(prompt_text,system_text):
    prompt_text = prompt_text.replace('\n\n', '\n')
    if system_text == '':
        response = client_qwen.chat.completions.create(
            model="qwen-plus-2025-09-11",
            # model="qwen-max-0125",
            # model="deepseek-reasoner",
            messages=[
                {"role": "system", "content": prompt_text},
            ],
            max_tokens=32768,
            stream=False,
            temperature=1.3,
            response_format={"type": "json_object"}
        )
    else:
        response = client_qwen.chat.completions.create(
            model="qwen-plus-2025-09-11",
            # model="qwen-max-0125",
            # model="deepseek-reasoner",
            messages=[
                {"role": "system", "content": system_text},
                {"role": "user", "content": prompt_text},
            ],
            max_tokens=32768,
            stream=False,
            temperature=1.3,
            response_format = {"type": "json_object"}
        )
    result = response.choices[0].message.content
    result = result.replace('\n\n', '\n')
    print(result)
    if result.startswith("```") and result.endswith("```"):
        json_str = re.search(r'```json\n([\s\S]*?)\n```', result, re.DOTALL).group(1)
        data = json.loads(json_str)
        return data
    json_result = json.loads(result)
    return json_result





RESEARCH_MODEL = "gemini-3-pro-preview"


def require_gemini_credentials():
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError(
            f"Set GEMINI_API_KEY for a provider that serves {RESEARCH_MODEL}. "
            "Google has retired this exact preview model."
        )
    endpoint = os.environ.get("GEMINI_BASE_URL", "").strip()
    if not endpoint or urlsplit(endpoint).hostname == "generativelanguage.googleapis.com":
        raise RuntimeError(
            f"Set GEMINI_BASE_URL to an endpoint verified to serve the original {RESEARCH_MODEL}. "
            "Google retired this checkpoint and changed what its model ID resolves to."
        )
    return key


def Gemini_Generate_Json(prompt_text, system_text):
    from .document_language import with_language_requirement

    key = require_gemini_credentials()
    base_url = os.environ["GEMINI_BASE_URL"].strip()
    client = OpenAI(api_key=key, base_url=base_url, timeout=240)
    system_text = with_language_requirement(system_text)
    content = prompt_text
    if system_text:
        content = f"【系统指令/背景设定】\n{system_text}\n\n【用户任务】\n{prompt_text}"
    response = client.chat.completions.create(
        model=RESEARCH_MODEL,
        messages=[{"role": "user", "content": content}],
        max_tokens=8192,
        temperature=0.7,
    )
    if not response.choices or not response.choices[0].message.content:
        raise ValueError("Gemini returned no content")
    result = response.choices[0].message.content.strip()
    try:
        return json.loads(result)
    except json.JSONDecodeError:
        fenced = re.search(r"```(?:json)?\s*(\{.*\}|\[.*\])\s*```", result, re.DOTALL)
        embedded = fenced or re.search(r"(\{.*\}|\[.*\])", result, re.DOTALL)
        if embedded:
            return json.loads(embedded.group(1))
        raise ValueError("Gemini did not return JSON") from None


def Gemini_Generate_onechat(prompt_text,system_text):
    prompt_text = prompt_text.replace('\n\n', '\n')
    if system_text == '':
        response = client2.chat.completions.create(model='gemini-2.5-pro-preview-05-06', messages=[
            {"role": "user", "content": prompt_text}
        ], temperature=1.3)

    else:
        response = client2.chat.completions.create(
            model="gemini-2.5-pro-preview-05-06",
            # model="deepseek-reasoner",
            messages=[
                {"role": "system", "content": system_text},
                {"role": "user", "content": prompt_text},
            ],
            temperature=1.3
        )
    print(response)
    result = response.choices[0].message.content
    result = result.replace('\n\n', '\n')
    return result
