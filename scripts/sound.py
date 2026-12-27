"""Add self-contained, opt-in sound to a new card template."""
import argparse
import base64
import json
from pathlib import Path

MODES = ("both", "effects", "music", "silent")
TYPES = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
         ".ogg": "audio/ogg", ".aac": "audio/aac"}

PLAYER = """
<script id="greeting-sound">
(()=>{
  const tracks = __TRACKS__.map(([src, loop]) => {
    const audio = new Audio(src);
    audio.loop = loop;
    audio.volume = loop ? .35 : .65;
    return audio;
  });
  const toggle = document.createElement('button');
  toggle.type = 'button';
  toggle.style.cssText = 'position:fixed;top:env(safe-area-inset-top,0px);right:12px;z-index:1000;font:16px sans-serif;padding:10px 14px;color:white;background:#222b;border:0;border-radius:24px';
  let active = false, muted = false;
  function sync(restart=false) {
    const play = active && !muted && !document.hidden;
    toggle.hidden = !active;
    toggle.textContent = muted ? '开启声音' : '静音';
    for (const audio of tracks) {
      if (restart) audio.currentTime = 0;
      if (!play) audio.pause();
      else if (restart || !audio.ended) audio.play().catch(e=>{
        if (e.name !== 'AbortError') toggle.textContent = '点击重试';
      });
    }
  }
  toggle.onclick = () => { muted = !muted && toggle.textContent !== '点击重试'; sync(); };
  document.body.append(toggle);
  document.querySelector('#open').addEventListener('click',()=>{active=true;sync(true)});
  document.querySelector('#again')?.addEventListener('click',()=>{active=false;sync(true)});
  document.addEventListener('visibilitychange',()=>sync());
  window.addEventListener('pagehide',()=>{active=false;sync()});
  sync();
})();
</script>
"""


def attach(page, mode, music=None, effect=None, source=None):
    if mode not in MODES or 'id="greeting-sound"' in page:
        raise ValueError("未知模式或已添加声音")
    wants_music = mode in ("both", "music")
    if wants_music != bool(music) or (mode in ("both", "effects")) != bool(effect):
        raise ValueError("音轨与模式不符")
    if (wants_music and source not in ("generated", "uploaded")) or (not wants_music and source):
        raise ValueError("仅含音乐时指定 generated 或 uploaded")
    if mode == "silent":
        return page
    if not any(x in page for x in ('id="open"', "id='open'")):
        raise ValueError("有声模板需要 #open 开信按钮")
    tracks = []
    for path, loop in [(music, True), (effect, False)]:
        if path:
            mime = TYPES.get(path.suffix.lower())
            if not mime or not path.stat().st_size:
                raise ValueError("音频格式不支持或文件为空")
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            tracks.append((f"data:{mime};base64,{data}", loop))
    player = PLAYER.replace("__TRACKS__", json.dumps(tracks))
    pos = page.lower().rfind("</body>")
    if pos < 0:
        pos = page.lower().rfind("</html>")
    if pos < 0:
        pos = len(page)
    return page[:pos] + player + page[pos:]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("--source", choices=("generated", "uploaded"))
    parser.add_argument("--music", type=Path)
    parser.add_argument("--effect", type=Path)
    args = parser.parse_args()
    result = attach(args.template.read_text(encoding="utf8"), args.mode,
                    args.music, args.effect, args.source)
    with args.output.open("x", encoding="utf8") as out:
        out.write(result)
