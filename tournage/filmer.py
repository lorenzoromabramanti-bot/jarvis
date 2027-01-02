"""Temporaire : filme le vrai écran et le vrai son pendant qu'on PARLE au vrai Bramio (câble audio virtuel). Rien n'est simulé."""
import asyncio, base64, ctypes, glob, json, os, re, subprocess, sys, time, urllib.request, winsound
import edge_tts, imageio_ffmpeg, psutil, pyautogui
from PIL import ImageGrab
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); pyautogui.FAILSAFE = False
FF = imageio_ffmpeg.get_ffmpeg_exe(); u = ctypes.windll.user32; t0 = None; reperes = []


def note(x): reperes.append([x, round(time.time() - t0, 2)]); print("REPERE", x, reperes[-1][1], flush=True)
def photo(n): ImageGrab.grab().convert("RGB").save(n + ".jpg", quality=70)
def lu(): return open("jarvis.log", encoding="utf-8", errors="replace").read()
def parler(n): winsound.PlaySound(f"{n}.wav", winsound.SND_FILENAME)


def sortir(nom):
    d = base64.b64encode(open(nom, "rb").read()).decode()
    print(f"@@DEBUT {nom}"); [print("@@" + d[i:i + 4000]) for i in range(0, len(d), 4000)]; print("@@FIN", flush=True)


def attendre(motif, delai, depuis=0):
    fin = time.time() + delai
    while time.time() < fin:
        if re.search(motif, lu()[depuis:]): return True
        time.sleep(.1)
    print("PAS VU", motif, flush=True); return False


def fenetres():
    r = []
    def f(h, _):
        b = ctypes.create_unicode_buffer(300); u.GetWindowTextW(ctypes.c_void_p(h), b, 300)
        if u.IsWindowVisible(ctypes.c_void_p(h)) and b.value: r.append((h, b.value))
        return True
    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(f), 0); return r


def placer(titre, x, y, l, h, exact=False):
    for w, n in fenetres():
        if (n == titre if exact else titre in n):
            u.ShowWindow(ctypes.c_void_p(w), 9); u.MoveWindow(ctypes.c_void_p(w), x, y, l, h, True); print("PLACE", n, flush=True)


# Une voix de synthèse pose les questions : c'est un essai.
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "py-spy"])
for n, t in (("1", "Bramio, pourquoi mon PC rame ?"), ("2", "Oui.")):
    asyncio.run(edge_tts.Communicate(t, "fr-FR-RemyMultilingualNeural").save(f"{n}.mp3"))
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", f"{n}.mp3", "-af", "adelay=250:all=1", "-ar", "48000", "-ac", "2", f"{n}.wav"], check=True)
# Ce que la reconnaissance vocale écrit quand on dit « Bramio », avec huit voix.
import speech_recognition as sr
sys.path.insert(0, ICI)
import oreille


def fin_de_parole(delai=25):
    """Attend que Bramio ait parlé puis se soit tu (écoute le même câble que lui)."""
    import numpy as np, pyaudio
    p = pyaudio.PyAudio(); flux = p.open(format=pyaudio.paInt16, channels=1, rate=44100, input=True, frames_per_buffer=4410)
    parle, silence, fin = False, 0, time.time() + delai
    while time.time() < fin and silence < 18:
        fort = np.abs(np.frombuffer(flux.read(4410, exception_on_overflow=False), np.int16).astype(int)).max() > 300
        parle = parle or fort; silence = 0 if fort or not parle else silence + 1
    flux.close(); p.terminate(); print("PAROLE", parle, flush=True)


import socket
for essai in range(2):
    a = time.time()
    try: socket.create_connection(("127.0.0.1", 8770), timeout=5)
    except OSError as e: print("REFUS", type(e).__name__, round(time.time() - a, 2), "s", flush=True)
journal = open("jarvis.log", "w", encoding="utf-8")
j = subprocess.Popen([sys.executable, "-u", "main2.py"], cwd=ICI, stdout=journal, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                     env={**os.environ, "PYTHONIOENCODING": "utf-8", "JARVIS_ORBE": "0", "BRAMIO_JOURNAL": "1"})
for _ in range(400):
    try:
        if json.load(urllib.request.urlopen("http://localhost:5173/api/status", timeout=5))["gateway"]: break
    except OSError: pass
    time.sleep(.7)
attendre("Microphone pret", 60); time.sleep(20)
print("fenêtres", fenetres(), flush=True)
for h, n in fenetres():
    if n not in ("Program Manager", "Bramio"): u.ShowWindow(ctypes.c_void_p(h), 6)
W = "https://fr.wikipedia.org/wiki/"
base = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", "--no-first-run", "--no-default-browser-check", "--lang=fr",
        "--disable-features=Translate", "--user-data-dir=" + os.path.abspath("profil-chrome")]
lourds = ["https://www.youtube.com/results?search_query=" + q for q in "supercar bugatti ferrari lamborghini python minecraft windows lune volcan espace mclaren porsche rallye drift".split()] + \
    ["https://www.openstreetmap.org/#map=%d/48.85/2.35" % z for z in range(8, 14)] + \
    ["https://www.ferrari.com/fr-FR", "https://www.porsche.com/france/", "https://www.bugatti.com/", "https://www.twitch.tv/", "https://open.spotify.com/", "https://www.canva.com/fr_fr/", "https://www.lemonde.fr/", "https://www.lequipe.fr/"] + \
    [W + x for x in "Ferrari Lamborghini Porsche Bugatti Lune Volcan Minecraft YouTube Google_Chrome Processeur".split()]
subprocess.Popen([*base, "--window-size=720,470", "--window-position=0,0", W + "Supercar"]); time.sleep(8)
n = 0
while psutil.virtual_memory().percent < 84 and n < 120:
    subprocess.Popen([*base, *[lourds[(n + k) % len(lourds)] for k in range(4)]]); n += 4; time.sleep(5)
    print("ONGLETS", n, psutil.virtual_memory().percent, flush=True)
time.sleep(10)
placer("Google Chrome", 0, 0, 720, 360); placer("Bramio", -80, 360, 880, 622, True); time.sleep(1)
for w, t in fenetres():
    if "Google Chrome" in t: u.SetForegroundWindow(ctypes.c_void_p(w))
pyautogui.hotkey("ctrl", "1"); time.sleep(5); photo("p0"); print("RAM", psutil.virtual_memory(), "onglets", n + 1, flush=True)
from tools import pc_controle as pc
chromes = [p for p in psutil.process_iter(["name", "memory_info"]) if (p.info["name"] or "").lower() == "chrome.exe"]
for nom, f in (("windows", lambda p: pc._memoire_windows(p.pid)), ("psutil", lambda p: p.memory_full_info().uss), ("rss", lambda p: p.info["memory_info"].rss)):
    try: a = time.time(); g = sum(map(f, chromes)) / 1024 ** 3; print("MEMOIRE", nom, len(chromes), f"{g:.2f} Go en {time.time() - a:.2f} s", flush=True)
    except Exception as e: print("MEMOIRE", nom, repr(e), flush=True)
a = time.time(); pc._gros_consommateurs(); print("MEMOIRE réponse complète", round(time.time() - a, 2), "s", flush=True)
son = subprocess.run([FF, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "x"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
cable = next((m for m in re.findall(r'"([^"@]+)"', son) if "CABLE Output" in m), None); print("CABLE", cable, flush=True)
film = subprocess.Popen([FF, "-y", "-loglevel", "warning", "-thread_queue_size", "1024", "-f", "gdigrab", "-framerate", "30", "-draw_mouse", "0",
    "-offset_x", "0", "-offset_y", "0", "-video_size", "720x984", "-i", "desktop", "-thread_queue_size", "1024", "-f", "dshow", "-i", f"audio={cable}",
    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", "brut.mkv"], stdin=subprocess.PIPE)
time.sleep(3); t0 = time.time(); d = len(lu())
import threading
def horodater():  # quand chaque ligne du journal arrive, et ce que fait Bramio pendant qu'on attend
    vu = len(lu()); dernier = 0; photos = 0
    while True:
        s = lu()
        for l in s[vu:].splitlines():
            if l.strip(): print(f"T {time.time() - t0:6.2f} {l[:150]}", flush=True)
            if "[ENTENDU]" in l and not photos: dernier = time.time(); photos = 5
        vu = len(s)
        if photos and time.time() - dernier > 6 - photos:
            photos -= 1; print("PILE", round(time.time() - t0, 2), subprocess.run(["venv/Scripts/py-spy.exe", "dump", "--pid", str(pid_py)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout[:6000], flush=True)
        time.sleep(.05)
pid_py = next((e.pid for e in psutil.Process(j.pid).children() if "python" in e.name().lower()), j.pid)
threading.Thread(target=horodater, daemon=True).start()
for essai in "123":
    d = len(lu()); note("parle1"); parler("1"); note("fin1"); attendre(r"\[ENTENDU\]", 12, d); note("entendu1"); photo("p1")
    if attendre(r"onglets \?", 12, d): break
note("reponse1"); time.sleep(3); photo("p2"); fin_de_parole(); note("tu1"); time.sleep(.3)
for essai in "12":
    d = len(lu()); note("parle2"); parler("2"); note("fin2")
    if attendre(r"\[ENTENDU\]", 6, d): break
note("entendu2"); attendre("C'est fermé|encore ouvert", 25, d); note("reponse2"); time.sleep(2); photo("p3"); fin_de_parole(12); note("tu2"); photo("p4"); time.sleep(1)
film.stdin.write(b"q"); film.stdin.flush(); film.wait(60)
subprocess.run([FF, "-y", "-loglevel", "error", "-i", "brut.mkv", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "film.mp4"], check=True)
json.dump(reperes, open("reperes.json", "w")); print("taille", os.path.getsize("film.mp4"), psutil.virtual_memory().percent)
subprocess.run(["taskkill", "/F", "/T", "/PID", str(j.pid)], capture_output=True); journal.close()
print(re.sub(r"cle=\S+", "cle=…", lu())[-9000:])
for f in [*sorted(glob.glob("p?.jpg")), "reperes.json", "film.mp4"]: sortir(f)
