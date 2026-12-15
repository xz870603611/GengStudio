import json
from pathlib import Path
import re
import sys
import uuid

home = Path.home() / "Library/Application Support/GengStudio"
voices = ["Grandpa (中文（中国大陆）)", "Tingting"]
roles = ["先生", "小夏"]
folder = home / "voices"
has_cast = (folder / "角色.json").exists()
portrait = ["scholar.jpg", "woman.jpg"]


def write_lines(idea):
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler
    path = home.parent / "JianJian/analysis-v1/topics"
    if not (path / "model.safetensors").exists():
        path = "mlx-community/Qwen2.5-1.5B-Instruct-4bit"
    model, tokenizer = load(str(path))
    instruction = """你是喜剧编剧。按用户的主题写四句接地气的喜剧对白，最后一句要有意外反转。
严格四行，每行只有台词，不要写动作、旁白、编号或解释。先生提问，小夏回答，先生追问，小夏吐槽。每句最多十四个汉字。
标题就是用户输入的主题。第一行必须直接提到主题中的关键事物。只输出如下四行并替换括号里的内容：
先生：<提问>
小夏：<回答>
先生：<追问>
小夏：<意外反转>"""
    if has_cast:
        instruction = instruction.replace("先生", "罗道人").replace("小夏", "女子")
        instruction = instruction.replace("罗道人追问", "剑侠客追问").replace("罗道人：<追问>", "剑侠客：<追问>")
    prompt = tokenizer.apply_chat_template([{"role": "system", "content": instruction},
                                            {"role": "user", "content": idea}],
                                           tokenize=False, add_generation_prompt=True)
    for temp in (0.35, 0.6, 0.8):
        reply = generate(model, tokenizer, prompt=prompt, max_tokens=170,
                         sampler=make_sampler(temp=temp), verbose=False)

        lines = []
        for row in reply.splitlines():
            text = re.sub(r"（[^）]*）|\([^)]*\)", "", row)
            text = re.sub(r"^.{0,9}?[：:]", "", text.strip()).strip(' “”。"')
            if text:
                lines.append(text)
        if len(set(lines[:4])) == 4 and all(len(x) <= 17 for x in lines[:4]):
            return lines[:4]
    raise ValueError("编剧模型未返回四句短对白，请把主题写得更具体再试。")


def storyboard(idea, lines):
    shots = []
    setup = "写实电影，雪后挂着红灯笼的北方院落，藏蓝古装灰胡子老先生与米色大衣红围巾年轻女子小夏，固定服装和面貌。"
    angles = ["双人全景，两人对视", "先生近景，举起红包提问", "小夏反打近景，轻轻一笑",
              "先生特写，挑眉追问", "小夏转向镜头，停半拍说出包袱"]
    for i, line in enumerate([""] + lines):
        speaker = (i-1) % 2
        source = "yard.jpg" if not i else ("reaction.jpg" if i == 3 else portrait[speaker])
        shots.append(dict(id=str(uuid.uuid4()), role=roles[speaker] if i else "全景",
                          line=line, voice=voices[speaker], source=source, lip=bool(i),
                          seconds=[2, 3, 3, 3, 4][i], prompt=setup + angles[i]))
    if has_cast:
        setting = "九十年代小卖部，罗道人身穿藏蓝白边道袍、紫白道冠，剑侠客红发紫衣，女子穿牛仔外套条纹衫。"
        for shot, name, view in zip(shots, ["小卖部", "罗道人", "女子", "剑侠客", "女子"],
                                    ["三人全景", "挑眉提问", "微笑作答", "惊讶追问", "看向镜头吐槽"]):
            shot.update(role=name, source=str(folder / (name + ".png")),
                        voice=name if name != "小卖部" else "罗道人", prompt=setting + view)
    return dict(title=idea[:22], shots=shots)


if __name__ == "__main__":
    req = json.loads(Path(sys.argv[1]).read_text())
    idea = req["idea"].strip()
    lines = (["你小时候压岁钱多少？", "每年都有一千块。", "那你存了不少吧？", "存我妈那儿，银行倒闭了。"]
             if req["mode"] == "sample" else write_lines(idea))
    Path(req["output"]).write_text(json.dumps(storyboard(idea, lines), ensure_ascii=False))
