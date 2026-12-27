"""Run the release pipeline with synthetic model replies. No network or research scores."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "AGENT_JWDS-master/Prompt"), str(ROOT / "CosyVoice-main")]

import getScriptRes as pipeline
from getAudio import CAST_FILE, SCRIPT_FILE, load_json, load_voices, prepare_speech


def replies(language):
    """Two synthetic scenes exercise both proofreader decisions and a trailing narration."""
    name, dialogue, narration = ("Lin", "Ready?", "Rain fell.") if language == "en" else ("小林", "准备好了吗？", "下雨了。")
    profile = {"规范化名称": name, "别名": [], "性别": "女", "年龄": "青年", "性格特征": ["勇敢"]}
    yield {"故事线框架": [{"场景": 1}, {"场景": 2}]}
    yield {"本章出场角色名列表": [name], "变化或新增角色": [profile]}
    yield {"改编大纲": [{"场景": 1}, {"场景": 2}]}
    for n in (1, 2):
        yield {"场景": n, "场景剧本": [{"角色": name, "对白": dialogue}]}
    for n in (1, 2):
        yield {"场景": n, "旁白内容": [{"插入位置": 1, "旁白": narration}]}
    scenes = [{"场景": n, "场景剧本": [
        {"角色": name, "内容": dialogue}, {"角色": "旁白", "内容": narration},
    ]} for n in (1, 2)]
    yield {"修订后的一对场景": [{"修订内容": scene} for scene in scenes]}
    yield from scenes
    yield {"审查结果": "通过", "问题清单": []}
    yield {"审查结果": "需修改", "问题清单": [{"修改建议": "简化"}]}
    yield scenes[1]
    for n in (1, 2):
        yield {"场景": n, "场景剧本": [{"台词位置": 0, "语气指导": "soft"}]}


class CheckAgents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.voices = load_voices()

    def test_audiences(self):
        self.assertEqual(len(self.voices), 338)
        for audience in pipeline.AUDIENCES:
            for language in ("zh", "en"):
                with self.subTest(audience=audience, language=language):
                    with tempfile.TemporaryDirectory() as folder:
                        self.run_case(Path(folder), audience, language)

    def test_paper_scene_loop(self):
        endings = []
        revisions = []
        boundaries = []

        def dialogue(source, profiles, plan, previous):
            scene = json.loads(plan)["场景"]
            endings.append(previous)
            return {"场景": scene, "场景剧本": [{"角色": "Lin", "对白": f"Draft {scene}"}]}

        def narration(source, plan, draft):
            return {"场景": json.loads(plan)["场景"], "旁白内容": []}

        def review(source, outline, script, profiles):
            scene = json.loads(script)
            needs_revision = scene["场景"] == 2 or scene["场景剧本"][0]["内容"].startswith("Draft")
            return {"审查结果": "需修改" if needs_revision else "通过", "问题清单": []}

        def revise(source, outline, script, feedback):
            scene = json.loads(script)
            revisions.append(scene["场景"])
            scene["场景剧本"][0]["内容"] = f"Final {scene['场景']}"
            return scene

        def continuity(outline, pair):
            pair = json.loads(pair)
            boundaries.append([scene["场景"] for scene in pair["剧本"]])
            return pair

        agents = SimpleNamespace(Dialogue_Generation=dialogue, Narration_Generation=narration,
                                 Conflict_Escalation=lambda a, b, c: json.loads(c), Proofreader=review,
                                 Script_Revision=revise, Scene_Continuity_Enhancer=continuity)
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()), patch("time.sleep"):
            manuscript = pipeline._paper_scenes("Source", Path(folder), agents,
                                                 [{"场景": n} for n in (1, 2, 3)], "[]")
        self.assertEqual(revisions, [1, 2, 2, 2, 2, 2, 3])
        self.assertEqual(boundaries, [[1, 2], [2, 3]])
        self.assertEqual(endings[0], "")
        self.assertIn("Final 1", endings[1])
        self.assertIn("Final 2", endings[2])
        self.assertEqual(len(manuscript["剧本"]), 3)

    def run_case(self, folder, audience, language):
        source = ROOT / "examples" / language / "novel.txt"
        data = iter(replies(language))

        def complete(**request):
            self.assertEqual(request["model"], "gemini-3-pro-preview")
            self.assertEqual(request["temperature"], 0.7)
            self.assertEqual(request["max_tokens"], 8192)
            message = request["messages"][0]["content"]
            self.assertEqual("Output language for this source is English." in message, language == "en")
            content = json.dumps(next(data), ensure_ascii=False)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

        with patch.dict(os.environ, {"GEMINI_API_KEY": "offline-test",
                                     "GEMINI_BASE_URL": "https://example.invalid/v1"}), \
                patch("utils.chat.OpenAI") as client, patch("time.sleep"), redirect_stdout(StringIO()):
            create = client.return_value.chat.completions.create
            create.side_effect = complete
            cast = pipeline.process_chapter(source, folder, audience=audience)
            self.assertEqual(create.call_count, 15)
            self.assertEqual(pipeline.process_chapter(source, folder, audience=audience), cast)
            self.assertEqual(create.call_count, 15)
        self.assertEqual(load_json(folder / CAST_FILE), cast)
        self.assertEqual(load_json(folder / "run.json")["language"], language)
        script = load_json(folder / SCRIPT_FILE)
        self.assertEqual(script["剧本"][0]["场景剧本"][0]["语气指导"], "soft")
        self.assertEqual(load_json(folder / "6_pre_script.json")["剧本"][0]["场景剧本"][-1]["角色"], "旁白")
        lines = prepare_speech(script, cast, self.voices)
        self.assertEqual(len(lines), 4)
        self.assertEqual(len({line["语音ID"] for line in lines}), 2)
        self.assertTrue(load_json(folder / "character_history.json")["1"][0]["配对声音"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
