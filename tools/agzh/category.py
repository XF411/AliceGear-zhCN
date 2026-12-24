"""给每条文本分类。以 - 开头的类别不翻译。"""
import re

# 显示名和建议翻译顺序。越靠前越先翻，重复的原文算在最靠前的类别里
CATEGORIES = {
    "ui": "界面与系统", "pregame": "登录前与报错", "prefab": "预制体文字", "code": "代码里的文字",
    "chara": "角色资料", "guide": "教程与引导", "quest": "关卡任务活动", "skill": "技能", "item": "道具称号扭蛋",
    "weapon": "武器", "gear": "装甲", "accessory": "饰品",
    "story": "主线剧情", "actress": "个人剧情", "commu": "角色剧情", "home": "主页对话", "lesson": "引导剧情", "factor": "因子演出",
    "event": "活动剧情", "festa": "学园祭剧情", "scene": "其他剧情", "const": "脚本里的地名等",
    "voice": "语音图鉴字幕", "quiz": "问答题", "unref": "没找到引用的主数据", "old": "没找到引用的剧情",
    "-reading": "排序用读音", "-dev": "开发测试", "-note": "备注和默认名",
}
ORDER = {c: i for i, c in enumerate(CATEGORIES)}
# 走剧情规则的类别：换行是两个字符 \\n，按脚本成批
SCENARIO = {"story", "actress", "commu", "home", "lesson", "factor", "event", "festa", "scene", "const", "old"}

MASTER = [
    (r"voice_gallery_actress_message_.*", "voice"), (r"quiz_.*", "quiz"),
    (r"actress_message|chara_message|chara_another_message|assist_chara(_status)?_message|company_message|voice_actor_message"
     r"|photo_actress_message|anothertune_message|enemy_message|dictio_message", "chara"),
    (r"tutorial_message|battle_message|fortune_teller_.*|episode_battle_message", "guide"),
    (r"skill_message|assist_skill_.*|master_element_message|qualia_message|item_additional_spskill_message", "skill"),
    (r"weapon_message", "weapon"), (r"parts_message", "gear"), (r"accessory_.*", "accessory"),
    (r".*quest_message|.*mission.*|event.*|fro.*|festa.*|march.*|actress_scenario_message|arbeit_message|fishing_message"
     r"|go_out.*|experience_center.*", "quest"),
    (r"item_.*|title_message|gacha_.*|present_message|reward_package_message|cube_message|evo_message|memoca_message"
     r"|gear_color_key_message|jukebox_message|music_message|consume_message|gradeup_item_message|photo_(background|stamp).*"
     r"|material_pack_message|subsc_message", "item"),
]
MASTER = [(re.compile(p + r"\Z"), c) for p, c in MASTER]

SCRIPT = [("story_", "story"), ("invation_story", "story"), ("actress_", "actress"), ("commu_", "commu"), ("home", "home"),
          ("factor_", "factor"), ("event_", "event"), ("invation_event", "event"), ("bheavyarms", "event"),
          ("festa", "festa"), ("dialogue", "lesson"), ("tutorial", "lesson"), ("battle_", "lesson")]
DEV = re.compile(r"testima|test_|kitetest|motion_|event_dummy|minigame_\w*Test", re.I)


def master(table, key):
    if "_READING_" in key:
        return "-reading"
    return next((c for p, c in MASTER if p.match(table)), "ui")


def script(name, referenced):
    if not referenced:
        return "-dev" if DEV.match(name) else "old"
    return next((c for p, c in SCRIPT if name.startswith(p)), "scene")
