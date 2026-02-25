import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext, messagebox
import os
import threading
import subprocess
import shutil
import json


# ══════════════════════════════════════════════════════════════════
# SECCION 1 — ANALISIS DE ARCHIVOS
# ══════════════════════════════════════════════════════════════════

def analizar_imagen(ruta):
    """Extrae metadatos de archivos de imagen usando Pillow."""
    try:
        from PIL import Image
        from PIL.ExifTags import TAGS
    except ImportError:
        return {"error": "Pillow no instalado. Ejecuta: pip install Pillow"}

    img = Image.open(ruta)
    ancho, alto = img.size
    modo    = img.mode
    formato = img.format

    profundidad_map = {
        "1": "1 bit (Blanco y Negro)", "L": "8 bits (Escala de grises)",
        "P": "8 bits (Paleta indexada)", "RGB": "24 bits (True Color)",
        "RGBA": "32 bits (True Color + Transparencia)", "CMYK": "32 bits (CMYK)",
        "YCbCr": "24 bits (YCbCr)",
    }
    compresion_map = {
        "JPEG": "Con perdida (DCT - Transformada Discreta del Coseno)",
        "PNG":  "Sin perdida (algoritmo Deflate/LZ77)",
        "BMP":  "Sin compresion (Raw - datos crudos)",
        "GIF":  "Sin perdida (LZW)", "TIFF": "Sin perdida o sin compresion",
        "WEBP": "Con o sin perdida (VP8/VP8L)",
    }
    modelo_color_map = {
        "RGB": "RGB (Modelo aditivo)", "RGBA": "RGB + Alpha",
        "CMYK": "CMYK (Modelo sustractivo)", "YCbCr": "YCbCr (JPEG)",
        "L": "Escala de grises", "P": "Paleta indexada (256 colores)",
    }

    tamanio_bytes = os.path.getsize(ruta)
    tamanio_mb    = tamanio_bytes / (1024 * 1024)

    exif_data = {}
    if formato == "JPEG":
        try:
            exif_raw = img._getexif()
            if exif_raw:
                for tag_id, valor in exif_raw.items():
                    tag = TAGS.get(tag_id, tag_id)
                    if tag in ("Make","Model","DateTime","Software",
                               "ExposureTime","ISOSpeedRatings","FocalLength"):
                        exif_data[tag] = str(valor)
        except Exception:
            exif_data["nota"] = "No se encontraron datos EXIF"

    return {
        "tipo":              "Imagen",
        "formato":           formato,
        "dimensiones":       f"{ancho} x {alto} pixeles",
        "profundidad_color": profundidad_map.get(modo, f"Modo: {modo}"),
        "modelo_color":      modelo_color_map.get(modo, modo),
        "tamanio_disco":     f"{tamanio_mb:.2f} MB ({tamanio_bytes:,} bytes)",
        "compresion":        compresion_map.get(formato, "Desconocida"),
        "exif":              exif_data if exif_data else {"nota": "No disponible"},
    }


def analizar_audio(ruta):
    """Extrae metadatos de archivos de audio usando TinyTag."""
    try:
        from tinytag import TinyTag
    except ImportError:
        return {"error": "TinyTag no instalado. Ejecuta: pip install tinytag"}

    tag = TinyTag.get(ruta)
    duracion_seg = tag.duration or 0
    minutos  = int(duracion_seg // 60)
    segundos = int(duracion_seg % 60)
    canales_map = {1: "Mono", 2: "Stereo", 6: "5.1 Surround"}
    canales = canales_map.get(tag.channels, f"{tag.channels} ch") if tag.channels else "Desconocido"

    ext = os.path.splitext(ruta)[1].lower()
    formato_map = {
        ".mp3":  "MP3 (MPEG-1 Audio Layer 3) - Perdida (Psicoacustico)",
        ".wav":  "WAV (PCM) - Sin compresion (datos en crudo)",
        ".flac": "FLAC (Free Lossless Audio Codec) - Sin perdida",
        ".aac":  "AAC (Advanced Audio Coding) - Con perdida",
        ".ogg":  "OGG Vorbis - Con perdida (libre de patentes)",
        ".m4a":  "M4A (MPEG-4 Audio) - Con perdida",
    }

    tamanio_bytes = os.path.getsize(ruta)
    tamanio_mb    = tamanio_bytes / (1024 * 1024)

    return {
        "tipo":               "Audio",
        "formato":            formato_map.get(ext, ext.upper()),
        "frecuencia_muestreo": f"{tag.samplerate:,} Hz" if tag.samplerate else "Desconocida",
        "canales":            canales,
        "bitrate":            f"{int(tag.bitrate)} kbps" if tag.bitrate else "Desconocido",
        "duracion":           f"{minutos}:{segundos:02d} minutos",
        "tamanio_disco":      f"{tamanio_mb:.2f} MB ({tamanio_bytes:,} bytes)",
        "titulo":             tag.title  or "N/A",
        "artista":            tag.artist or "N/A",
        "album":              tag.album  or "N/A",
        "anio":               str(tag.year) if tag.year else "N/A",
        "_samplerate_num":    tag.samplerate or 44100,
    }


def analizar_video_ffprobe(ruta):
    """
    MEJORA 3: Usa ffprobe para obtener el codec EXACTO de video y audio.
    Retorna None si ffprobe no esta disponible (fallback a OpenCV).
    """
    if not shutil.which("ffprobe"):
        return None

    cmd = ["ffprobe", "-v", "quiet", "-print_format", "json",
           "-show_streams", "-show_format", ruta]
    try:
        resultado = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        data = json.loads(resultado.stdout)
    except Exception:
        return None

    streams  = data.get("streams", [])
    fmt_info = data.get("format", {})

    info_video = next((s for s in streams if s.get("codec_type") == "video"), {})
    info_audio = next((s for s in streams if s.get("codec_type") == "audio"), {})

    duracion_seg = float(fmt_info.get("duration", 0))
    minutos  = int(duracion_seg // 60)
    segundos = int(duracion_seg % 60)

    tamanio_bytes = os.path.getsize(ruta)
    tamanio_mb    = tamanio_bytes / (1024 * 1024)

    fps_raw = info_video.get("r_frame_rate", "0/1")
    try:
        num, den = fps_raw.split("/")
        fps = float(num) / float(den)
    except Exception:
        fps = 0.0

    ext = os.path.splitext(ruta)[1].lower()
    contenedor_map = {
        ".mp4": "MP4 (MPEG-4 Part 14)", ".avi": "AVI (Audio Video Interleave)",
        ".mkv": "MKV (Matroska)", ".mov": "MOV (QuickTime)", ".webm": "WebM (Matroska)",
    }

    ancho = info_video.get("width", 0)
    alto  = info_video.get("height", 0)
    resolucion_map = {
        (1920,1080): "Full HD (1080p)", (1280,720): "HD (720p)",
        (3840,2160): "4K UHD", (7680,4320): "8K UHD", (640,480): "SD (480p)",
    }
    etiqueta = resolucion_map.get((ancho, alto), "Resolucion personalizada")

    return {
        "tipo":           "Video",
        "contenedor":     contenedor_map.get(ext, ext.upper()),
        "codec_video":    info_video.get("codec_long_name", info_video.get("codec_name", "Desconocido")),
        "codec_audio":    info_audio.get("codec_long_name", info_audio.get("codec_name", "N/A")),
        "resolucion":     f"{ancho} x {alto} pixeles ({etiqueta})",
        "fps":            f"{fps:.2f} fotogramas/segundo",
        "bitrate_total":  f"{int(int(fmt_info.get('bit_rate', 0)) / 1000)} kbps",
        "duracion":       f"{minutos}:{segundos:02d} minutos",
        "tamanio_disco":  f"{tamanio_mb:.2f} MB ({tamanio_bytes:,} bytes)",
        "fuente_analisis": "ffprobe (analisis preciso de codecs)",
    }


def analizar_video(ruta):
    """Analiza video con ffprobe (MEJORA 3) y cae a OpenCV si no esta disponible."""
    resultado = analizar_video_ffprobe(ruta)
    if resultado:
        return resultado

    try:
        import cv2
    except ImportError:
        return {"error": "OpenCV no instalado. Ejecuta: pip install opencv-python"}

    cap = cv2.VideoCapture(ruta)
    if not cap.isOpened():
        return {"error": "No se pudo abrir el archivo de video."}

    fps          = cap.get(cv2.CAP_PROP_FPS)
    ancho        = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    alto         = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()

    duracion_seg = total_frames / fps if fps > 0 else 0
    minutos  = int(duracion_seg // 60)
    segundos = int(duracion_seg % 60)
    tamanio_bytes = os.path.getsize(ruta)
    tamanio_mb    = tamanio_bytes / (1024 * 1024)

    ext = os.path.splitext(ruta)[1].lower()
    contenedor_map = {
        ".mp4": "MP4 (MPEG-4 Part 14)", ".avi": "AVI (Audio Video Interleave)",
        ".mkv": "MKV (Matroska)", ".mov": "MOV (QuickTime)", ".webm": "WebM (Matroska)",
    }
    resolucion_map = {
        (1920,1080): "Full HD (1080p)", (1280,720): "HD (720p)",
        (3840,2160): "4K UHD", (640,480): "SD (480p)",
    }

    return {
        "tipo":           "Video",
        "contenedor":     contenedor_map.get(ext, ext.upper()),
        "codec_video":    "Instala ffprobe para codec exacto",
        "resolucion":     f"{ancho} x {alto} ({resolucion_map.get((ancho,alto), 'Personalizada')})",
        "fps":            f"{fps:.2f} fotogramas/segundo",
        "total_frames":   f"{total_frames:,} frames",
        "duracion":       f"{minutos}:{segundos:02d} minutos",
        "tamanio_disco":  f"{tamanio_mb:.2f} MB ({tamanio_bytes:,} bytes)",
        "fuente_analisis": "OpenCV (fallback - instalar ffprobe para detalle de codecs)",
    }


def detectar_tipo_y_analizar(ruta):
    """Detecta tipo de archivo por extension y llama al analizador correcto."""
    ext = os.path.splitext(ruta)[1].lower()
    ext_imagen = {".jpg",".jpeg",".png",".bmp",".gif",".tiff",".tif",".webp"}
    ext_audio  = {".mp3",".wav",".flac",".aac",".ogg",".m4a",".wma"}
    ext_video  = {".mp4",".avi",".mkv",".mov",".wmv",".webm",".flv"}

    if ext in ext_imagen:   return analizar_imagen(ruta)
    elif ext in ext_audio:  return analizar_audio(ruta)
    elif ext in ext_video:  return analizar_video(ruta)
    else: return {"error": f"Extension '{ext}' no soportada."}


def formatear_resultado(nombre_archivo, datos):
    """Convierte el diccionario de resultados en texto formateado."""
    lineas = ["=" * 62, "  ANALISIS DE ARCHIVO MULTIMEDIA", "=" * 62,
              f"  Archivo : {nombre_archivo}"]
    if "error" in datos:
        lineas += [f"  ERROR   : {datos['error']}", "=" * 62]
        return "\n".join(lineas)

    lineas += [f"  Tipo    : {datos.get('tipo', '')}", "-" * 62]
    etiquetas = {
        "formato":"Formato","dimensiones":"Dimensiones",
        "profundidad_color":"Profundidad de color","modelo_color":"Modelo de color",
        "compresion":"Compresion","tamanio_disco":"Tamanio en disco",
        "frecuencia_muestreo":"Frecuencia de muestreo","canales":"Canales",
        "bitrate":"Bitrate","bitrate_total":"Bitrate total","duracion":"Duracion",
        "titulo":"Titulo","artista":"Artista","album":"Album","anio":"Anio",
        "contenedor":"Contenedor","codec_video":"Codec de video",
        "codec_audio":"Codec de audio","resolucion":"Resolucion",
        "fps":"FPS","total_frames":"Total frames","fuente_analisis":"Fuente del analisis",
    }
    ignorar = {"tipo","exif","_samplerate_num"}
    for clave, valor in datos.items():
        if clave in ignorar: continue
        etiqueta = etiquetas.get(clave, clave.replace("_"," ").capitalize())
        lineas.append(f"  {etiqueta:<26}: {valor}")

    if "exif" in datos and datos["exif"]:
        lineas += ["-" * 62, "  Metadatos EXIF:"]
        for k, v in datos["exif"].items():
            lineas.append(f"    {k:<24}: {v}")
    lineas.append("=" * 62)
    return "\n".join(lineas)


# ══════════════════════════════════════════════════════════════════
# MEJORA 1 — CONVERSION DE FORMATOS CON FFMPEG
# ══════════════════════════════════════════════════════════════════

def convertir_con_ffmpeg(ruta_origen, ruta_destino, callback_estado):
    """
    MEJORA 1: Convierte un archivo multimedia usando FFmpeg via subprocess.
    Permite transformar entre formatos de imagen, audio y video.
    """
    if not shutil.which("ffmpeg"):
        callback_estado("ERROR: FFmpeg no esta instalado o no esta en el PATH.\n"
                        "Descargalo en https://ffmpeg.org/download.html")
        return

    callback_estado(f"Convirtiendo:\n  {os.path.basename(ruta_origen)}"
                    f"\n  -> {os.path.basename(ruta_destino)}\n\nEspera...")
    cmd = ["ffmpeg", "-y", "-i", ruta_origen, ruta_destino]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode == 0:
            tam = os.path.getsize(ruta_destino) / (1024 * 1024)
            callback_estado(f"Conversion completada.\n\n"
                            f"Archivo    : {os.path.basename(ruta_destino)}\n"
                            f"Tamanio    : {tam:.2f} MB\n"
                            f"Ubicacion  : {ruta_destino}")
        else:
            callback_estado(f"FFmpeg reporto un error:\n{proc.stderr[-600:]}")
    except subprocess.TimeoutExpired:
        callback_estado("Error: timeout de conversion (120 s).")
    except Exception as e:
        callback_estado(f"Error inesperado: {e}")


class VentanaConversion(tk.Toplevel):
    """Ventana emergente — MEJORA 1: Convertidor de formatos con FFmpeg."""
    FORMATOS_IMAGEN = [".jpg",".png",".bmp",".webp",".tiff",".gif"]
    FORMATOS_AUDIO  = [".mp3",".wav",".flac",".aac",".ogg",".m4a"]
    FORMATOS_VIDEO  = [".mp4",".avi",".mkv",".mov",".webm"]

    def __init__(self, parent, ruta_origen):
        super().__init__(parent)
        self.ruta_origen = ruta_origen
        self.title("Convertir Archivo — FFmpeg")
        self.geometry("520x430")
        self.configure(bg="#1e1e2e")
        self.resizable(False, False)
        self._construir_ui()

    def _construir_ui(self):
        BG, FG = "#1e1e2e", "#cdd6f4"
        tk.Label(self, text="Convertidor de Formatos", font=("Courier New",14,"bold"),
                 bg=BG, fg="#cba6f7").pack(pady=(18,2))
        tk.Label(self, text="Powered by FFmpeg", font=("Courier New",9),
                 bg=BG, fg="#6c7086").pack()
        ttk.Separator(self, orient="horizontal").pack(fill="x", padx=20, pady=10)

        frame_origen = tk.Frame(self, bg=BG)
        frame_origen.pack(fill="x", padx=20)
        tk.Label(frame_origen, text="Archivo origen:", font=("Courier New",9),
                 bg=BG, fg=FG).pack(anchor="w")
        tk.Label(frame_origen, text=os.path.basename(self.ruta_origen),
                 font=("Courier New",10,"bold"), bg=BG, fg="#89b4fa",
                 wraplength=460).pack(anchor="w")

        ext_origen = os.path.splitext(self.ruta_origen)[1].lower()
        if ext_origen in self.FORMATOS_IMAGEN:   opciones = self.FORMATOS_IMAGEN
        elif ext_origen in self.FORMATOS_AUDIO:  opciones = self.FORMATOS_AUDIO
        else:                                     opciones = self.FORMATOS_VIDEO

        frame_fmt = tk.Frame(self, bg=BG)
        frame_fmt.pack(fill="x", padx=20, pady=(14,4))
        tk.Label(frame_fmt, text="Convertir a:", font=("Courier New",10),
                 bg=BG, fg=FG).pack(anchor="w")
        self.var_formato = tk.StringVar()
        menu = ttk.Combobox(frame_fmt, textvariable=self.var_formato,
                            values=[f for f in opciones if f != ext_origen],
                            state="readonly", font=("Courier New",11), width=14)
        menu.pack(anchor="w", pady=4)
        if menu["values"]: menu.current(0)

        frame_dest = tk.Frame(self, bg=BG)
        frame_dest.pack(fill="x", padx=20, pady=(8,4))
        tk.Label(frame_dest, text="Guardar en:", font=("Courier New",9),
                 bg=BG, fg=FG).pack(anchor="w")
        frame_ent = tk.Frame(frame_dest, bg=BG)
        frame_ent.pack(fill="x")
        self.var_destino = tk.StringVar(value=os.path.dirname(self.ruta_origen))
        tk.Entry(frame_ent, textvariable=self.var_destino, font=("Courier New",9),
                 bg="#313244", fg=FG, insertbackground=FG, relief="flat",
                 bd=3).pack(side="left", fill="x", expand=True, ipady=4)
        tk.Button(frame_ent, text="...", command=self._elegir_carpeta,
                  font=("Courier New",9), bg="#45475a", fg=FG,
                  relief="flat", cursor="hand2").pack(side="left", padx=(4,0))

        tk.Button(self, text="Iniciar conversion", command=self._iniciar,
                  font=("Courier New",11,"bold"), bg="#a6e3a1", fg="#1e1e2e",
                  relief="flat", cursor="hand2", padx=14, pady=6).pack(pady=12)

        self.area_estado = scrolledtext.ScrolledText(
            self, font=("Courier New",9), bg="#181825", fg="#a6e3a1",
            relief="flat", bd=3, height=6, state="disabled")
        self.area_estado.pack(fill="both", expand=True, padx=20, pady=(0,16))

    def _elegir_carpeta(self):
        carpeta = filedialog.askdirectory(title="Carpeta de destino", parent=self)
        if carpeta: self.var_destino.set(carpeta)

    def _iniciar(self):
        fmt = self.var_formato.get()
        carpeta = self.var_destino.get()
        if not fmt or not carpeta:
            messagebox.showwarning("Datos incompletos","Selecciona formato y carpeta.", parent=self)
            return
        nombre_base  = os.path.splitext(os.path.basename(self.ruta_origen))[0]
        ruta_destino = os.path.join(carpeta, nombre_base + fmt)
        threading.Thread(target=convertir_con_ffmpeg,
                         args=(self.ruta_origen, ruta_destino, self._set_estado),
                         daemon=True).start()

    def _set_estado(self, texto):
        self.after(0, self._escribir_estado, texto)

    def _escribir_estado(self, texto):
        self.area_estado.config(state="normal")
        self.area_estado.delete("1.0","end")
        self.area_estado.insert("end", texto)
        self.area_estado.config(state="disabled")


# ══════════════════════════════════════════════════════════════════
# MEJORA 2 — VISUALIZADOR DE FORMA DE ONDA (WAVEFORM)
# ══════════════════════════════════════════════════════════════════

def mostrar_waveform(ruta, ventana_padre):
    """
    MEJORA 2: Genera y muestra la forma de onda de un archivo de audio
    usando matplotlib embebido en Tkinter.
    - WAV: se lee directamente con la libreria estandar wave
    - Otros formatos: se decodifican a PCM crudo mediante FFmpeg
    """
    try:
        import matplotlib
        matplotlib.use("TkAgg")
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        import numpy as np
    except ImportError:
        messagebox.showerror("Libreria faltante",
                             "Instala matplotlib y numpy:\npip install matplotlib numpy",
                             parent=ventana_padre)
        return

    ext = os.path.splitext(ruta)[1].lower()
    samples    = None
    samplerate = 44100

    if ext == ".wav":
        import wave
        try:
            with wave.open(ruta, "rb") as wf:
                samplerate = wf.getframerate()
                n_channels = wf.getnchannels()
                sampwidth  = wf.getsampwidth()
                raw        = wf.readframes(wf.getnframes())
            dtype_map = {1: np.int8, 2: np.int16, 4: np.int32}
            samples = np.frombuffer(raw, dtype=dtype_map.get(sampwidth, np.int16))
            if n_channels > 1:
                samples = samples.reshape(-1, n_channels).mean(axis=1)
        except Exception as e:
            messagebox.showerror("Error WAV", str(e), parent=ventana_padre)
            return

    elif shutil.which("ffmpeg"):
        # Decodificar cualquier formato de audio a PCM 16-bit mono a 22050 Hz
        cmd = ["ffmpeg", "-v", "quiet", "-i", ruta, "-f", "s16le",
               "-acodec", "pcm_s16le", "-ac", "1", "-ar", "22050", "pipe:1"]
        try:
            proc    = subprocess.run(cmd, capture_output=True, timeout=30)
            samples = np.frombuffer(proc.stdout, dtype=np.int16)
            samplerate = 22050
        except Exception as e:
            messagebox.showerror("Error FFmpeg", str(e), parent=ventana_padre)
            return
    else:
        messagebox.showwarning(
            "FFmpeg requerido",
            "Para visualizar MP3/FLAC/OGG necesitas FFmpeg en el PATH.\n"
            "Descargalo en https://ffmpeg.org/download.html\n\n"
            "Los archivos .wav no requieren FFmpeg.",
            parent=ventana_padre)
        return

    if samples is None or len(samples) == 0:
        messagebox.showerror("Sin datos","No se pudo leer el audio.", parent=ventana_padre)
        return

    ventana_wave = tk.Toplevel(ventana_padre)
    ventana_wave.title(f"Waveform — {os.path.basename(ruta)}")
    ventana_wave.geometry("860x380")
    ventana_wave.configure(bg="#1e1e2e")

    duracion_seg = len(samples) / samplerate
    tk.Label(ventana_wave,
             text=f"Forma de Onda — {os.path.basename(ruta)}",
             font=("Courier New",12,"bold"), bg="#1e1e2e", fg="#cba6f7").pack(pady=(10,2))
    tk.Label(ventana_wave,
             text=(f"Duracion: {int(duracion_seg//60)}:{int(duracion_seg%60):02d} min  |  "
                   f"Muestras: {len(samples):,}  |  Samplerate: {samplerate:,} Hz"),
             font=("Courier New",9), bg="#1e1e2e", fg="#6c7086").pack()

    # Submuestrear para eficiencia grafica (max 80,000 puntos)
    factor = max(1, len(samples) // 80_000)
    muestras_plot = samples[::factor]
    tiempo = np.linspace(0, duracion_seg, len(muestras_plot))

    fig = Figure(figsize=(8.4, 2.8), facecolor="#181825")
    ax  = fig.add_subplot(111, facecolor="#181825")
    ax.plot(tiempo, muestras_plot, color="#89b4fa", linewidth=0.4, alpha=0.85)
    ax.set_xlabel("Tiempo (segundos)", color="#6c7086", fontsize=8)
    ax.set_ylabel("Amplitud",          color="#6c7086", fontsize=8)
    ax.tick_params(colors="#6c7086", labelsize=7)
    for spine in ax.spines.values():
        spine.set_edgecolor("#313244")
    fig.tight_layout(pad=1.2)

    canvas = FigureCanvasTkAgg(fig, master=ventana_wave)
    canvas.draw()
    canvas.get_tk_widget().pack(fill="both", expand=True, padx=14, pady=(4,14))


# ══════════════════════════════════════════════════════════════════
# MEJORA 4 — COMPARADOR DE ARCHIVOS LADO A LADO
# ══════════════════════════════════════════════════════════════════

class VentanaComparador(tk.Toplevel):
    """
    MEJORA 4: Compara las propiedades tecnicas de dos archivos multimedia
    lado a lado, mostrando diferencias de tamanio y formato.
    """
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Comparador de Archivos Multimedia")
        self.geometry("1000x600")
        self.configure(bg="#1e1e2e")
        self.resizable(True, True)
        self.ruta_a = tk.StringVar()
        self.ruta_b = tk.StringVar()
        self._construir_ui()

    def _construir_ui(self):
        BG, FG = "#1e1e2e", "#cdd6f4"
        tk.Label(self, text="Comparador de Archivos Multimedia",
                 font=("Courier New",14,"bold"), bg=BG, fg="#cba6f7").pack(pady=(16,2))
        tk.Label(self, text="Compara propiedades tecnicas de dos archivos lado a lado",
                 font=("Courier New",9), bg=BG, fg="#6c7086").pack()
        ttk.Separator(self, orient="horizontal").pack(fill="x", padx=20, pady=10)

        frame_sel = tk.Frame(self, bg=BG)
        frame_sel.pack(fill="x", padx=20, pady=4)

        colores = ["#89b4fa", "#f38ba8"]
        for col, (label, var) in enumerate([("Archivo A:", self.ruta_a),
                                            ("Archivo B:", self.ruta_b)]):
            frame_col = tk.Frame(frame_sel, bg=BG)
            frame_col.grid(row=0, column=col, padx=(0 if col==0 else 12,0), sticky="ew")
            frame_sel.columnconfigure(col, weight=1)
            tk.Label(frame_col, text=label, font=("Courier New",10,"bold"),
                     bg=BG, fg=colores[col]).pack(anchor="w")
            frame_ent = tk.Frame(frame_col, bg=BG)
            frame_ent.pack(fill="x")
            tk.Entry(frame_ent, textvariable=var, font=("Courier New",9),
                     bg="#313244", fg=FG, insertbackground=FG,
                     relief="flat", bd=3).pack(side="left", fill="x", expand=True, ipady=5)
            tk.Button(frame_ent, text="Abrir",
                      command=lambda v=var: self._seleccionar(v),
                      font=("Courier New",9), bg="#45475a", fg=FG,
                      relief="flat", cursor="hand2").pack(side="left", padx=(4,0))

        tk.Button(self, text="Comparar", command=self._comparar,
                  font=("Courier New",11,"bold"), bg="#a6e3a1", fg="#1e1e2e",
                  relief="flat", cursor="hand2", padx=16, pady=6).pack(pady=10)

        frame_res = tk.Frame(self, bg=BG)
        frame_res.pack(fill="both", expand=True, padx=20, pady=(0,16))
        self.areas = []
        for col, titulo in enumerate(["Archivo A", "Archivo B"]):
            frame_c = tk.Frame(frame_res, bg=BG)
            frame_c.pack(side="left", fill="both", expand=True,
                         padx=(0 if col==0 else 8, 0))
            tk.Label(frame_c, text=titulo, font=("Courier New",10,"bold"),
                     bg=BG, fg=colores[col]).pack(anchor="w", pady=(0,4))
            area = scrolledtext.ScrolledText(
                frame_c, font=("Courier New",9), bg="#181825", fg="#a6e3a1",
                relief="flat", bd=3, state="disabled")
            area.pack(fill="both", expand=True)
            self.areas.append(area)

    def _seleccionar(self, var):
        tipos = [("Archivos Multimedia",
                  "*.jpg *.jpeg *.png *.bmp *.mp3 *.wav *.flac *.mp4 *.avi *.mkv"),
                 ("Todos los archivos","*.*")]
        ruta = filedialog.askopenfilename(filetypes=tipos, parent=self)
        if ruta: var.set(ruta)

    def _comparar(self):
        ruta_a = self.ruta_a.get().strip()
        ruta_b = self.ruta_b.get().strip()
        if not ruta_a or not ruta_b:
            messagebox.showwarning("Falta archivo","Selecciona ambos archivos.", parent=self)
            return
        for r in [ruta_a, ruta_b]:
            if not os.path.isfile(r):
                messagebox.showerror("No encontrado", f"No existe:\n{r}", parent=self)
                return
        threading.Thread(target=self._ejecutar,
                         args=(ruta_a, ruta_b), daemon=True).start()

    def _ejecutar(self, ruta_a, ruta_b):
        datos_a = detectar_tipo_y_analizar(ruta_a)
        datos_b = detectar_tipo_y_analizar(ruta_b)
        texto_a = formatear_resultado(os.path.basename(ruta_a), datos_a)
        texto_b = formatear_resultado(os.path.basename(ruta_b), datos_b)

        try:
            tam_a = os.path.getsize(ruta_a)
            tam_b = os.path.getsize(ruta_b)
            if tam_a > 0 and tam_b > 0:
                diff = abs(tam_a - tam_b) / (1024 * 1024)
                if tam_a <= tam_b:
                    ratio = tam_b / tam_a
                    texto_a += f"\n{'='*62}\n  COMPARATIVA: A es {ratio:.1f}x mas pequeno que B\n  Diferencia: {diff:.2f} MB"
                    texto_b += f"\n{'='*62}\n  COMPARATIVA: B es {ratio:.1f}x mas grande que A\n  Diferencia: {diff:.2f} MB"
                else:
                    ratio = tam_a / tam_b
                    texto_a += f"\n{'='*62}\n  COMPARATIVA: A es {ratio:.1f}x mas grande que B\n  Diferencia: {diff:.2f} MB"
                    texto_b += f"\n{'='*62}\n  COMPARATIVA: B es {ratio:.1f}x mas pequeno que A\n  Diferencia: {diff:.2f} MB"
        except Exception:
            pass

        self.after(0, self._mostrar, texto_a, texto_b)

    def _mostrar(self, texto_a, texto_b):
        for area, texto in zip(self.areas, [texto_a, texto_b]):
            area.config(state="normal")
            area.delete("1.0","end")
            area.insert("end", texto)
            area.config(state="disabled")


# ══════════════════════════════════════════════════════════════════
# INTERFAZ GRAFICA PRINCIPAL (TKINTER)
# ══════════════════════════════════════════════════════════════════

class MultimediaAnalyzerApp:
    """
    Clase principal de la aplicacion GUI.
    Integra el analisis de archivos y los cuatro modulos de trabajo a futuro:
      - Boton 'Convertir formato'  -> MEJORA 1 (FFmpeg)
      - Boton 'Ver Waveform'       -> MEJORA 2 (matplotlib)
      - Analisis de codec exacto   -> MEJORA 3 (ffprobe, automatico)
      - Boton 'Comparar archivos'  -> MEJORA 4 (comparador lado a lado)
    """

    def __init__(self, root):
        self.root = root
        self.root.title("Multimedia File Analyzer — Ivan Reyes")
        self.root.geometry("820x680")
        self.root.resizable(True, True)
        self.root.configure(bg="#1e1e2e")
        self._ultimo_tipo = None
        self._ultima_ruta = None
        self._construir_ui()

    def _construir_ui(self):
        BG, FG = "#1e1e2e", "#cdd6f4"

        # Encabezado
        frame_titulo = tk.Frame(self.root, bg=BG)
        frame_titulo.pack(fill="x", padx=20, pady=(18,4))
        tk.Label(frame_titulo, text="Multimedia File Analyzer",
                 font=("Courier New",18,"bold"), bg=BG, fg="#cba6f7").pack(anchor="w")
        tk.Label(frame_titulo,
                 text="Analiza imagenes, audio y video  |  FFmpeg  |  Waveform  |  Comparador  |  PSNR/SSIM  |  Espectrograma  |  Reproductor",
                 font=("Courier New",9), bg=BG, fg="#6c7086").pack(anchor="w")
        ttk.Separator(self.root, orient="horizontal").pack(fill="x", padx=20, pady=6)

        # Selector de archivo
        frame_sel = tk.Frame(self.root, bg=BG)
        frame_sel.pack(fill="x", padx=20, pady=4)
        tk.Label(frame_sel, text="Archivo seleccionado:", font=("Courier New",10),
                 bg=BG, fg=FG).pack(anchor="w")
        frame_ent = tk.Frame(frame_sel, bg=BG)
        frame_ent.pack(fill="x", pady=(3,0))
        self.var_ruta = tk.StringVar()
        tk.Entry(frame_ent, textvariable=self.var_ruta, font=("Courier New",10),
                 bg="#313244", fg=FG, insertbackground=FG,
                 relief="flat", bd=4).pack(side="left", fill="x", expand=True, ipady=6)
        tk.Button(frame_ent, text=" Examinar ", command=self._seleccionar_archivo,
                  font=("Courier New",10,"bold"), bg="#89b4fa", fg="#1e1e2e",
                  relief="flat", cursor="hand2", padx=10).pack(side="left", padx=(6,0))

        # Botones principales
        frame_btn = tk.Frame(self.root, bg=BG)
        frame_btn.pack(fill="x", padx=20, pady=8)
        self.btn_analizar = tk.Button(frame_btn, text="Analizar Archivo",
                                      command=self._iniciar_analisis,
                                      font=("Courier New",11,"bold"), bg="#a6e3a1", fg="#1e1e2e",
                                      relief="flat", cursor="hand2", padx=14, pady=6)
        self.btn_analizar.pack(side="left")
        tk.Button(frame_btn, text="Limpiar", command=self._limpiar,
                  font=("Courier New",10), bg="#45475a", fg=FG,
                  relief="flat", cursor="hand2", padx=10, pady=6).pack(side="left", padx=(6,0))

        # Botones de trabajos a futuro
        frame_fut = tk.Frame(self.root, bg=BG)
        frame_fut.pack(fill="x", padx=20, pady=(0,6))
        tk.Label(frame_fut, text="Herramientas avanzadas:", font=("Courier New",9),
                 bg=BG, fg="#6c7086").pack(side="left", padx=(0,10))

        self.btn_convertir = tk.Button(frame_fut, text="Convertir formato (FFmpeg)",
                                       command=self._abrir_convertidor,
                                       font=("Courier New",9), bg="#f9e2af", fg="#1e1e2e",
                                       relief="flat", cursor="hand2",
                                       padx=8, pady=4, state="disabled")
        self.btn_convertir.pack(side="left", padx=(0,5))

        self.btn_waveform = tk.Button(frame_fut, text="Ver Waveform",
                                      command=self._abrir_waveform,
                                      font=("Courier New",9), bg="#cba6f7", fg="#1e1e2e",
                                      relief="flat", cursor="hand2",
                                      padx=8, pady=4, state="disabled")
        self.btn_waveform.pack(side="left", padx=(0,5))

        tk.Button(frame_fut, text="Comparar archivos",
                  command=self._abrir_comparador,
                  font=("Courier New",9), bg="#89dceb", fg="#1e1e2e",
                  relief="flat", cursor="hand2", padx=8, pady=4).pack(side="left", padx=(0,5))

        # Segunda fila de herramientas avanzadas (nuevas mejoras)
        frame_fut2 = tk.Frame(self.root, bg=BG)
        frame_fut2.pack(fill="x", padx=20, pady=(0,6))
        tk.Label(frame_fut2, text="Nuevas herramientas:    ", font=("Courier New",9),
                 bg=BG, fg="#6c7086").pack(side="left", padx=(0,10))

        self.btn_psnr = tk.Button(frame_fut2, text="Metricas PSNR/SSIM",
                                  command=self._abrir_psnr_ssim,
                                  font=("Courier New",9), bg="#fab387", fg="#1e1e2e",
                                  relief="flat", cursor="hand2",
                                  padx=8, pady=4)
        self.btn_psnr.pack(side="left", padx=(0,5))

        self.btn_espectro = tk.Button(frame_fut2, text="Espectrograma MP3",
                                      command=self._abrir_espectrograma,
                                      font=("Courier New",9), bg="#a6e3a1", fg="#1e1e2e",
                                      relief="flat", cursor="hand2",
                                      padx=8, pady=4, state="disabled")
        self.btn_espectro.pack(side="left", padx=(0,5))

        self.btn_player = tk.Button(frame_fut2, text="Reproductor PTS",
                                    command=self._abrir_reproductor,
                                    font=("Courier New",9), bg="#f38ba8", fg="#1e1e2e",
                                    relief="flat", cursor="hand2",
                                    padx=8, pady=4, state="disabled")
        self.btn_player.pack(side="left")

        # Barra de estado
        self.var_estado = tk.StringVar(value="Listo. Selecciona un archivo para comenzar.")
        tk.Label(self.root, textvariable=self.var_estado, font=("Courier New",9),
                 bg=BG, fg="#6c7086", anchor="w").pack(fill="x", padx=22)

        # Area de resultados
        frame_res = tk.Frame(self.root, bg=BG)
        frame_res.pack(fill="both", expand=True, padx=20, pady=(6,20))
        tk.Label(frame_res, text="Resultado del analisis:", font=("Courier New",10),
                 bg=BG, fg=FG).pack(anchor="w")
        self.area_resultado = scrolledtext.ScrolledText(
            frame_res, font=("Courier New",10), bg="#181825", fg="#a6e3a1",
            insertbackground="#a6e3a1", relief="flat", bd=4,
            state="disabled", wrap="word")
        self.area_resultado.pack(fill="both", expand=True, pady=(4,0))

    # Metodos de analisis

    def _seleccionar_archivo(self):
        tipos = [
            ("Archivos Multimedia",
             "*.jpg *.jpeg *.png *.bmp *.gif *.webp "
             "*.mp3 *.wav *.flac *.aac *.ogg *.m4a "
             "*.mp4 *.avi *.mkv *.mov *.webm"),
            ("Imagenes","*.jpg *.jpeg *.png *.bmp *.gif *.webp *.tiff"),
            ("Audio","*.mp3 *.wav *.flac *.aac *.ogg *.m4a *.wma"),
            ("Video","*.mp4 *.avi *.mkv *.mov *.wmv *.webm *.flv"),
            ("Todos","*.*"),
        ]
        ruta = filedialog.askopenfilename(title="Seleccionar archivo multimedia", filetypes=tipos)
        if ruta: self.var_ruta.set(ruta)

    def _iniciar_analisis(self):
        ruta = self.var_ruta.get().strip()
        if not ruta:
            messagebox.showwarning("Sin archivo","Selecciona un archivo primero.")
            return
        if not os.path.isfile(ruta):
            messagebox.showerror("No encontrado", f"No existe el archivo:\n{ruta}")
            return
        self.btn_analizar.config(state="disabled", text="Analizando...")
        self.var_estado.set("Procesando archivo, por favor espera...")
        threading.Thread(target=self._ejecutar_analisis, args=(ruta,), daemon=True).start()

    def _ejecutar_analisis(self, ruta):
        try:
            datos = detectar_tipo_y_analizar(ruta)
            texto = formatear_resultado(os.path.basename(ruta), datos)
            tipo  = datos.get("tipo", "")
        except Exception as e:
            texto = f"Error inesperado:\n{str(e)}"
            tipo  = ""
        self.root.after(0, self._mostrar_resultado, texto, ruta, tipo)

    def _mostrar_resultado(self, texto, ruta, tipo):
        self.area_resultado.config(state="normal")
        self.area_resultado.delete("1.0","end")
        self.area_resultado.insert("end", texto)
        self.area_resultado.config(state="disabled")
        self.btn_analizar.config(state="normal", text="Analizar Archivo")
        self.var_estado.set("Analisis completado.")
        self._ultima_ruta = ruta
        self._ultimo_tipo = tipo
        self.btn_convertir.config(state="normal")
        self.btn_waveform.config(state="normal" if tipo == "Audio" else "disabled")
        self.btn_espectro.config(state="normal" if tipo == "Audio" else "disabled")
        self.btn_player.config(state="normal" if tipo in ("Audio", "Video") else "disabled")

    def _limpiar(self):
        self.var_ruta.set("")
        self.area_resultado.config(state="normal")
        self.area_resultado.delete("1.0","end")
        self.area_resultado.config(state="disabled")
        self.var_estado.set("Listo. Selecciona un archivo para comenzar.")
        self.btn_convertir.config(state="disabled")
        self.btn_waveform.config(state="disabled")
        self.btn_espectro.config(state="disabled")
        self.btn_player.config(state="disabled")
        self._ultima_ruta = None
        self._ultimo_tipo = None

    # Metodos de trabajos a futuro

    def _abrir_convertidor(self):
        """MEJORA 1: Abre convertidor de formatos con FFmpeg."""
        if not self._ultima_ruta:
            messagebox.showwarning("Sin archivo","Analiza un archivo primero.")
            return
        VentanaConversion(self.root, self._ultima_ruta)

    def _abrir_waveform(self):
        """MEJORA 2: Muestra la forma de onda del archivo de audio."""
        if not self._ultima_ruta or self._ultimo_tipo != "Audio":
            messagebox.showwarning("No aplicable","Analiza un archivo de audio primero.")
            return
        self.var_estado.set("Generando waveform...")
        threading.Thread(target=mostrar_waveform,
                         args=(self._ultima_ruta, self.root),
                         daemon=True).start()
        self.root.after(600, lambda: self.var_estado.set("Analisis completado."))

    def _abrir_comparador(self):
        """MEJORA 4: Abre el comparador de archivos lado a lado."""
        VentanaComparador(self.root)

    def _abrir_psnr_ssim(self):
        """MEJORA 5: Abre la ventana de metricas PSNR/SSIM."""
        VentanaPSNR_SSIM(self.root)

    def _abrir_espectrograma(self):
        """MEJORA 6: Muestra espectrograma del archivo de audio."""
        if not self._ultima_ruta or self._ultimo_tipo != "Audio":
            messagebox.showwarning("No aplicable","Analiza un archivo de audio primero.")
            return
        self.var_estado.set("Generando espectrograma...")
        threading.Thread(target=mostrar_espectrograma,
                         args=(self._ultima_ruta, self.root),
                         daemon=True).start()
        self.root.after(800, lambda: self.var_estado.set("Analisis completado."))

    def _abrir_reproductor(self):
        """MEJORA 7: Abre el reproductor multimedia con informacion PTS."""
        if not self._ultima_ruta or self._ultimo_tipo not in ("Audio", "Video"):
            messagebox.showwarning("No aplicable","Analiza un archivo de audio o video primero.")
            return
        VentanaReproductorPTS(self.root, self._ultima_ruta)


# ══════════════════════════════════════════════════════════════════
# MEJORA 5 — METRICAS OBJETIVAS DE CALIDAD: PSNR Y SSIM
# ══════════════════════════════════════════════════════════════════

class VentanaPSNR_SSIM(tk.Toplevel):
    """
    MEJORA 5: Calcula y visualiza las metricas objetivas de calidad de imagen
    PSNR (Peak Signal-to-Noise Ratio) y SSIM (Structural Similarity Index)
    para cuantificar la degradacion causada por compresion con perdida.

    Conceptos:
    - PSNR: Relacion entre la potencia maxima de la senal y el ruido de
      compresion. Se expresa en dB. Valores > 40 dB indican calidad alta;
      valores < 20 dB, degradacion severa.
    - SSIM: Mide similitud estructural (luminancia, contraste, estructura)
      entre 0 (nada similar) y 1 (identicas). Correlaciona mejor con la
      percepcion humana que el PSNR.

    Metodologia: se comprime la imagen de referencia a JPEG con distintos
    niveles de calidad (10, 30, 50, 70, 90) y se calculan PSNR y SSIM
    respecto al original, permitiendo visualizar la curva calidad vs. tamano.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self.title("Metricas de Calidad — PSNR y SSIM")
        self.geometry("900x680")
        self.configure(bg="#1e1e2e")
        self.resizable(True, True)
        self.ruta_ref = tk.StringVar()
        self._construir_ui()

    def _construir_ui(self):
        BG, FG = "#1e1e2e", "#cdd6f4"
        tk.Label(self, text="Metricas Objetivas de Calidad: PSNR & SSIM",
                 font=("Courier New", 14, "bold"), bg=BG, fg="#cba6f7").pack(pady=(16, 2))
        tk.Label(self,
                 text="Cuantifica la degradacion por compresion con perdida (JPEG) en distintos niveles de calidad",
                 font=("Courier New", 8), bg=BG, fg="#6c7086").pack()
        ttk.Separator(self, orient="horizontal").pack(fill="x", padx=20, pady=8)

        frame_sel = tk.Frame(self, bg=BG)
        frame_sel.pack(fill="x", padx=20, pady=4)
        tk.Label(frame_sel, text="Imagen de referencia (PNG/BMP/TIFF recomendado):",
                 font=("Courier New", 9), bg=BG, fg=FG).pack(anchor="w")
        frame_ent = tk.Frame(frame_sel, bg=BG)
        frame_ent.pack(fill="x", pady=(3, 0))
        tk.Entry(frame_ent, textvariable=self.ruta_ref, font=("Courier New", 9),
                 bg="#313244", fg=FG, insertbackground=FG,
                 relief="flat", bd=3).pack(side="left", fill="x", expand=True, ipady=5)
        tk.Button(frame_ent, text=" Abrir ", command=self._seleccionar,
                  font=("Courier New", 9), bg="#45475a", fg=FG,
                  relief="flat", cursor="hand2").pack(side="left", padx=(4, 0))

        # Marco de teoria
        frame_teoria = tk.Frame(self, bg="#181825", relief="flat", bd=2)
        frame_teoria.pack(fill="x", padx=20, pady=6)
        teoria = (
            "  PSNR = 10 · log₁₀(MAX² / MSE)  |  "
            "MSE = media del cuadrado de las diferencias pixel a pixel\n"
            "  SSIM ∈ [-1, 1]  —  1 = imagen identica  |  "
            "Modela luminancia, contraste y estructura conjuntamente"
        )
        tk.Label(frame_teoria, text=teoria, font=("Courier New", 8),
                 bg="#181825", fg="#89b4fa", justify="left").pack(anchor="w", padx=8, pady=6)

        tk.Button(self, text="Calcular PSNR y SSIM",
                  command=self._calcular, font=("Courier New", 11, "bold"),
                  bg="#a6e3a1", fg="#1e1e2e", relief="flat", cursor="hand2",
                  padx=14, pady=6).pack(pady=8)

        self.var_estado = tk.StringVar(value="Selecciona una imagen y presiona Calcular.")
        tk.Label(self, textvariable=self.var_estado, font=("Courier New", 9),
                 bg=BG, fg="#6c7086").pack()

        self.frame_grafica = tk.Frame(self, bg=BG)
        self.frame_grafica.pack(fill="both", expand=True, padx=20, pady=(4, 16))

    def _seleccionar(self):
        tipos = [("Imagenes", "*.png *.bmp *.tiff *.tif *.jpg *.jpeg *.webp"),
                 ("Todos", "*.*")]
        ruta = filedialog.askopenfilename(title="Imagen de referencia",
                                          filetypes=tipos, parent=self)
        if ruta:
            self.ruta_ref.set(ruta)

    def _calcular(self):
        ruta = self.ruta_ref.get().strip()
        if not ruta or not os.path.isfile(ruta):
            messagebox.showwarning("Sin imagen", "Selecciona una imagen valida.", parent=self)
            return
        self.var_estado.set("Calculando metricas, por favor espera...")
        threading.Thread(target=self._ejecutar, args=(ruta,), daemon=True).start()

    def _ejecutar(self, ruta):
        try:
            from PIL import Image
            import numpy as np
        except ImportError:
            self.after(0, lambda: messagebox.showerror(
                "Dependencias faltantes",
                "Instala Pillow y numpy:\npip install Pillow numpy", parent=self))
            return

        try:
            img_orig = Image.open(ruta).convert("RGB")
        except Exception as e:
            self.after(0, lambda: messagebox.showerror("Error", str(e), parent=self))
            return

        arr_orig = np.array(img_orig, dtype=np.float64)
        calidades  = [10, 20, 30, 40, 50, 60, 70, 80, 90, 95]
        psnr_vals  = []
        ssim_vals  = []
        tam_vals   = []
        tam_orig   = os.path.getsize(ruta) / 1024  # KB

        import io
        for q in calidades:
            buf = io.BytesIO()
            img_orig.save(buf, format="JPEG", quality=q)
            tam_vals.append(buf.tell() / 1024)
            buf.seek(0)
            img_comp = Image.open(buf).convert("RGB")
            arr_comp = np.array(img_comp, dtype=np.float64)

            # PSNR
            mse = np.mean((arr_orig - arr_comp) ** 2)
            if mse == 0:
                psnr_vals.append(float("inf"))
            else:
                psnr_vals.append(10 * np.log10((255.0 ** 2) / mse))

            # SSIM simplificado (por canal, promedio)
            ssim_canal = []
            for c in range(3):
                a = arr_orig[:, :, c]
                b = arr_comp[:, :, c]
                mu_a, mu_b = a.mean(), b.mean()
                sig_a = a.std()
                sig_b = b.std()
                sig_ab = ((a - mu_a) * (b - mu_b)).mean()
                C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
                ssim_canal.append(
                    (2 * mu_a * mu_b + C1) * (2 * sig_ab + C2) /
                    ((mu_a**2 + mu_b**2 + C1) * (sig_a**2 + sig_b**2 + C2))
                )
            ssim_vals.append(float(np.mean(ssim_canal)))

        self.after(0, self._mostrar_graficas, calidades, psnr_vals, ssim_vals,
                   tam_vals, tam_orig, os.path.basename(ruta))

    def _mostrar_graficas(self, calidades, psnr_vals, ssim_vals, tam_vals, tam_orig, nombre):
        try:
            import matplotlib
            matplotlib.use("TkAgg")
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        except ImportError:
            messagebox.showerror("Falta matplotlib", "pip install matplotlib", parent=self)
            return

        for w in self.frame_grafica.winfo_children():
            w.destroy()

        fig = Figure(figsize=(10, 5.5), facecolor="#181825")
        fig.suptitle(f"Calidad de compresion JPEG — {nombre}",
                     color="#cdd6f4", fontsize=10, fontfamily="monospace")

        # Subplot 1: PSNR vs Calidad
        ax1 = fig.add_subplot(1, 3, 1, facecolor="#1e1e2e")
        ax1.plot(calidades, psnr_vals, color="#89b4fa", marker="o", linewidth=1.8)
        ax1.axhline(40, color="#a6e3a1", linestyle="--", linewidth=0.8, label="40 dB (buena)")
        ax1.axhline(30, color="#f38ba8", linestyle="--", linewidth=0.8, label="30 dB (aceptable)")
        ax1.set_title("PSNR vs Calidad JPEG", color="#cdd6f4", fontsize=9)
        ax1.set_xlabel("Calidad JPEG", color="#6c7086", fontsize=8)
        ax1.set_ylabel("PSNR (dB)", color="#6c7086", fontsize=8)
        ax1.tick_params(colors="#6c7086", labelsize=7)
        ax1.legend(fontsize=7, labelcolor="#6c7086",
                   facecolor="#313244", edgecolor="#45475a")
        for sp in ax1.spines.values(): sp.set_edgecolor("#313244")

        # Subplot 2: SSIM vs Calidad
        ax2 = fig.add_subplot(1, 3, 2, facecolor="#1e1e2e")
        ax2.plot(calidades, ssim_vals, color="#cba6f7", marker="s", linewidth=1.8)
        ax2.axhline(0.95, color="#a6e3a1", linestyle="--", linewidth=0.8, label="0.95 (alta)")
        ax2.set_ylim(0, 1.05)
        ax2.set_title("SSIM vs Calidad JPEG", color="#cdd6f4", fontsize=9)
        ax2.set_xlabel("Calidad JPEG", color="#6c7086", fontsize=8)
        ax2.set_ylabel("SSIM", color="#6c7086", fontsize=8)
        ax2.tick_params(colors="#6c7086", labelsize=7)
        ax2.legend(fontsize=7, labelcolor="#6c7086",
                   facecolor="#313244", edgecolor="#45475a")
        for sp in ax2.spines.values(): sp.set_edgecolor("#313244")

        # Subplot 3: Tamanio vs PSNR (curva calidad-tamano)
        ax3 = fig.add_subplot(1, 3, 3, facecolor="#1e1e2e")
        ax3.plot(tam_vals, psnr_vals, color="#f9e2af", marker="^", linewidth=1.8)
        ax3.axvline(tam_orig, color="#f38ba8", linestyle=":", linewidth=1,
                    label=f"Original {tam_orig:.0f} KB")
        ax3.set_title("PSNR vs Tamanio (KB)", color="#cdd6f4", fontsize=9)
        ax3.set_xlabel("Tamanio JPEG (KB)", color="#6c7086", fontsize=8)
        ax3.set_ylabel("PSNR (dB)", color="#6c7086", fontsize=8)
        ax3.tick_params(colors="#6c7086", labelsize=7)
        ax3.legend(fontsize=7, labelcolor="#6c7086",
                   facecolor="#313244", edgecolor="#45475a")
        for sp in ax3.spines.values(): sp.set_edgecolor("#313244")

        fig.tight_layout(rect=[0, 0, 1, 0.94], pad=1.5)

        canvas = FigureCanvasTkAgg(fig, master=self.frame_grafica)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

        # Tabla resumen en texto
        resumen = f"\n  {'Calidad':>8}  {'PSNR (dB)':>10}  {'SSIM':>8}  {'Tamano KB':>10}\n"
        resumen += "  " + "-" * 44 + "\n"
        for q, p, s, t in zip(calidades, psnr_vals, ssim_vals, tam_vals):
            psnr_str = f"{p:.2f}" if p != float("inf") else "∞"
            resumen += f"  {q:>8}  {psnr_str:>10}  {s:>8.4f}  {t:>10.1f}\n"

        area = scrolledtext.ScrolledText(
            self.frame_grafica, font=("Courier New", 8), bg="#181825", fg="#a6e3a1",
            relief="flat", bd=2, height=6, state="normal")
        area.insert("end", resumen)
        area.config(state="disabled")
        area.pack(fill="x", pady=(4, 0))

        self.var_estado.set(
            f"Metricas calculadas para {nombre}  |  "
            f"PSNR q=50: {psnr_vals[4]:.1f} dB  |  SSIM q=50: {ssim_vals[4]:.4f}")


# ══════════════════════════════════════════════════════════════════
# MEJORA 6 — ESPECTROGRAMA INTERACTIVO (ENMASCARAMIENTO PSICOACUSTICO)
# ══════════════════════════════════════════════════════════════════

def mostrar_espectrograma(ruta, ventana_padre):
    """
    MEJORA 6: Genera un espectrograma interactivo de un archivo de audio,
    permitiendo observar visualmente el efecto del enmascaramiento psicoacustico
    presente en archivos MP3.

    Enmascaramiento psicoacustico:
    - Simultaneo en frecuencia: una senal intensa enmascara frecuencias cercanas
      debiles, por lo que el codificador puede eliminarlas sin perdida perceptual.
    - Temporal: el oido tarda ~200 ms en recuperarse; sonidos debiles pre/post
      un sonido fuerte pueden eliminarse.
    - El espectrograma muestra bandas de baja energia (oscuras) que el encoder
      ha descartado o reducido, revelando el "perfil" de compresion psicoacustica.

    Requiere: matplotlib, numpy, scipy. Para formatos no-WAV tambien FFmpeg.
    """
    try:
        import matplotlib
        matplotlib.use("TkAgg")
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
        import numpy as np
        from scipy.signal import spectrogram as scipy_spectrogram
    except ImportError:
        messagebox.showerror(
            "Librerias faltantes",
            "Instala las dependencias:\npip install matplotlib numpy scipy",
            parent=ventana_padre)
        return

    ext = os.path.splitext(ruta)[1].lower()
    samples = None
    samplerate = 44100

    if ext == ".wav":
        import wave
        try:
            with wave.open(ruta, "rb") as wf:
                samplerate = wf.getframerate()
                n_channels = wf.getnchannels()
                sampwidth  = wf.getsampwidth()
                raw        = wf.readframes(wf.getnframes())
            dtype_map = {1: np.int8, 2: np.int16, 4: np.int32}
            samples = np.frombuffer(raw, dtype=dtype_map.get(sampwidth, np.int16)).astype(np.float32)
            if n_channels > 1:
                samples = samples.reshape(-1, n_channels).mean(axis=1)
        except Exception as e:
            messagebox.showerror("Error WAV", str(e), parent=ventana_padre)
            return
    elif shutil.which("ffmpeg"):
        cmd = ["ffmpeg", "-v", "quiet", "-i", ruta, "-f", "s16le",
               "-acodec", "pcm_s16le", "-ac", "1", "-ar", "22050", "pipe:1"]
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=30)
            samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32)
            samplerate = 22050
        except Exception as e:
            messagebox.showerror("Error FFmpeg", str(e), parent=ventana_padre)
            return
    else:
        messagebox.showwarning(
            "FFmpeg requerido",
            "Para MP3/FLAC/OGG necesitas FFmpeg en el PATH.\n"
            "Descargalo en https://ffmpeg.org/download.html",
            parent=ventana_padre)
        return

    if samples is None or len(samples) == 0:
        messagebox.showerror("Sin datos", "No se pudo leer el audio.", parent=ventana_padre)
        return

    # Normalizar
    max_val = np.abs(samples).max()
    if max_val > 0:
        samples = samples / max_val

    ventana_esp = tk.Toplevel(ventana_padre)
    ventana_esp.title(f"Espectrograma — {os.path.basename(ruta)}")
    ventana_esp.geometry("960x560")
    ventana_esp.configure(bg="#1e1e2e")

    duracion_seg = len(samples) / samplerate
    info_txt = (
        f"Duracion: {int(duracion_seg//60)}:{int(duracion_seg%60):02d} min  |  "
        f"Samplerate: {samplerate:,} Hz  |  "
        f"Formato: {os.path.splitext(ruta)[1].upper()}"
    )
    tk.Label(ventana_esp,
             text=f"Espectrograma — {os.path.basename(ruta)}",
             font=("Courier New", 12, "bold"), bg="#1e1e2e", fg="#cba6f7").pack(pady=(10, 0))
    tk.Label(ventana_esp, text=info_txt,
             font=("Courier New", 8), bg="#1e1e2e", fg="#6c7086").pack()

    # Nota explicativa sobre enmascaramiento
    nota = ("El eje Y muestra las frecuencias (Hz). Las zonas oscuras/vacias en MP3 "
            "son frecuencias que el encoder descarto por enmascaramiento psicoacustico.")
    tk.Label(ventana_esp, text=nota, font=("Courier New", 8),
             bg="#1e1e2e", fg="#fab387", wraplength=900).pack(pady=(2, 0))

    # Limitar a 60 s para eficiencia
    max_muestras = int(min(len(samples), samplerate * 60))
    samples_plot = samples[:max_muestras]

    nperseg = min(2048, len(samples_plot))
    freq, t_spec, Sxx = scipy_spectrogram(
        samples_plot, fs=samplerate,
        nperseg=nperseg, noverlap=nperseg // 2,
        window="hann")

    Sxx_db = 10 * np.log10(np.maximum(Sxx, 1e-10))

    fig = Figure(figsize=(10, 4.2), facecolor="#181825")
    ax  = fig.add_subplot(111, facecolor="#181825")

    img = ax.pcolormesh(t_spec, freq, Sxx_db,
                        shading="gouraud", cmap="inferno",
                        vmin=Sxx_db.max() - 80, vmax=Sxx_db.max())
    fig.colorbar(img, ax=ax, label="Intensidad (dB)", pad=0.01).ax.tick_params(labelsize=7)

    ax.set_ylim(0, min(samplerate / 2, 16000))
    ax.set_xlabel("Tiempo (segundos)", color="#6c7086", fontsize=8)
    ax.set_ylabel("Frecuencia (Hz)", color="#6c7086", fontsize=8)
    ax.set_title(
        "Espectrograma de tiempo-frecuencia (STFT con ventana Hann)",
        color="#cdd6f4", fontsize=9, pad=6)
    ax.tick_params(colors="#6c7086", labelsize=7)
    for sp in ax.spines.values(): sp.set_edgecolor("#313244")
    fig.tight_layout(pad=1.2)

    canvas = FigureCanvasTkAgg(fig, master=ventana_esp)
    canvas.draw()
    canvas.get_tk_widget().pack(fill="both", expand=True, padx=14, pady=(4, 0))

    # Toolbar interactiva (zoom, pan, guardar)
    toolbar_frame = tk.Frame(ventana_esp, bg="#1e1e2e")
    toolbar_frame.pack(fill="x", padx=14)
    toolbar = NavigationToolbar2Tk(canvas, toolbar_frame)
    toolbar.config(background="#1e1e2e")
    toolbar.update()


# ══════════════════════════════════════════════════════════════════
# MEJORA 7 — REPRODUCTOR MULTIMEDIA CON MARCAS TEMPORALES PTS
# ══════════════════════════════════════════════════════════════════

class VentanaReproductorPTS(tk.Toplevel):
    """
    MEJORA 7: Reproductor multimedia basico que demuestra la sincronizacion
    audio-video mediante marcas temporales PTS (Presentation Time Stamp).

    PTS (Presentation Time Stamp):
    - Valor temporal adjunto a cada frame/muestra que indica exactamente
      CUANDO debe presentarse al usuario.
    - Expresado en unidades de timebase (ej. 1/44100 para audio a 44.1 kHz).
    - El demuxer lee los paquetes del contenedor; el decoder los convierte a
      frames; el renderer los presenta cuando reloj_sistema == PTS * timebase.
    - La sincronizacion A/V se logra comparando el PTS de audio con el de video
      y retrasando el flujo mas adelantado.

    Esta ventana extrae y muestra los PTS reales de los paquetes del archivo
    usando ffprobe, y simula la linea de tiempo de reproduccion.

    Requiere: ffprobe en PATH.
    """

    def __init__(self, parent, ruta):
        super().__init__(parent)
        self.ruta   = ruta
        self.title(f"Reproductor PTS — {os.path.basename(ruta)}")
        self.geometry("900x640")
        self.configure(bg="#1e1e2e")
        self.resizable(True, True)
        self._pos_seg = 0.0
        self._duracion = 0.0
        self._reproduciendo = False
        self._job_after = None
        self._pts_data  = []
        self._slider_interno = False   # bandera anti-recursion
        self._construir_ui()
        threading.Thread(target=self._cargar_pts, daemon=True).start()

    def _construir_ui(self):
        BG, FG = "#1e1e2e", "#cdd6f4"
        tk.Label(self, text="Reproductor con PTS (Presentation Time Stamp)",
                 font=("Courier New", 13, "bold"), bg=BG, fg="#cba6f7").pack(pady=(14, 0))
        tk.Label(self,
                 text="Visualiza como el contenedor sincroniza audio y video mediante marcas PTS/DTS",
                 font=("Courier New", 8), bg=BG, fg="#6c7086").pack()
        ttk.Separator(self, orient="horizontal").pack(fill="x", padx=20, pady=8)

        # Info del archivo
        self.frame_info = tk.Frame(self, bg="#181825")
        self.frame_info.pack(fill="x", padx=20, pady=2)
        self.var_info = tk.StringVar(value="Cargando datos de streams y PTS...")
        tk.Label(self.frame_info, textvariable=self.var_info,
                 font=("Courier New", 8), bg="#181825", fg="#89b4fa",
                 justify="left", anchor="w").pack(fill="x", padx=8, pady=4)

        # Barra de progreso / linea de tiempo
        frame_prog = tk.Frame(self, bg=BG)
        frame_prog.pack(fill="x", padx=20, pady=6)
        tk.Label(frame_prog, text="Posicion:", font=("Courier New", 9),
                 bg=BG, fg=FG).pack(side="left")
        self.var_pos = tk.StringVar(value="0:00")
        tk.Label(frame_prog, textvariable=self.var_pos,
                 font=("Courier New", 9, "bold"), bg=BG, fg="#a6e3a1",
                 width=7).pack(side="left")
        self.slider = ttk.Scale(frame_prog, from_=0, to=100,
                                orient="horizontal", command=self._on_slider)
        self.slider.pack(side="left", fill="x", expand=True, padx=8)
        self.var_dur = tk.StringVar(value="0:00")
        tk.Label(frame_prog, textvariable=self.var_dur,
                 font=("Courier New", 9), bg=BG, fg="#6c7086",
                 width=7).pack(side="left")

        # Controles
        frame_ctrl = tk.Frame(self, bg=BG)
        frame_ctrl.pack(pady=4)
        self.btn_play = tk.Button(frame_ctrl, text="▶  Reproducir",
                                  command=self._toggle_play,
                                  font=("Courier New", 11, "bold"),
                                  bg="#a6e3a1", fg="#1e1e2e",
                                  relief="flat", cursor="hand2", padx=14, pady=6)
        self.btn_play.pack(side="left", padx=(0, 8))
        tk.Button(frame_ctrl, text="⏮  Inicio",
                  command=self._ir_inicio,
                  font=("Courier New", 10), bg="#45475a", fg=FG,
                  relief="flat", cursor="hand2", padx=10, pady=6).pack(side="left")

        ttk.Separator(self, orient="horizontal").pack(fill="x", padx=20, pady=6)

        # Panel PTS
        tk.Label(self, text="Tabla de paquetes PTS/DTS extraidos con ffprobe:",
                 font=("Courier New", 9, "bold"), bg=BG, fg=FG).pack(anchor="w", padx=22)
        tk.Label(self,
                 text="  PTS = Presentation Time Stamp  |  DTS = Decoding Time Stamp  |  "
                      "Stream 0=video  Stream 1=audio",
                 font=("Courier New", 7), bg=BG, fg="#6c7086").pack(anchor="w", padx=22)

        self.area_pts = scrolledtext.ScrolledText(
            self, font=("Courier New", 8), bg="#181825", fg="#cdd6f4",
            relief="flat", bd=3, height=10)
        self.area_pts.pack(fill="both", expand=True, padx=20, pady=(4, 0))

        # Panel grafica PTS
        tk.Label(self, text="Linea de tiempo PTS audio vs. video:",
                 font=("Courier New", 9, "bold"), bg=BG, fg=FG).pack(anchor="w", padx=22, pady=(6, 0))
        self.frame_grafica = tk.Frame(self, bg=BG, height=140)
        self.frame_grafica.pack(fill="x", padx=20, pady=(2, 14))
        self.frame_grafica.pack_propagate(False)

    def _cargar_pts(self):
        if not shutil.which("ffprobe"):
            self.after(0, lambda: self.var_info.set(
                "ffprobe no encontrado. Instala FFmpeg para ver datos PTS."))
            return

        # Informacion de streams
        cmd_streams = ["ffprobe", "-v", "quiet", "-print_format", "json",
                       "-show_streams", "-show_format", self.ruta]
        try:
            res = subprocess.run(cmd_streams, capture_output=True, text=True, timeout=15)
            data = json.loads(res.stdout)
        except Exception:
            self.after(0, lambda: self.var_info.set("Error al leer streams con ffprobe."))
            return

        streams  = data.get("streams", [])
        fmt_info = data.get("format", {})
        self._duracion = float(fmt_info.get("duration", 0))

        info_lineas = []
        for s in streams:
            tipo     = s.get("codec_type", "?").upper()
            codec    = s.get("codec_name", "?")
            idx      = s.get("index", "?")
            tb       = s.get("time_base", "?")
            r_fps    = s.get("r_frame_rate", "")
            info_lineas.append(
                f"  Stream #{idx} [{tipo}]  Codec: {codec:<10}  "
                f"Timebase: {tb:<12}  FPS: {r_fps}")
        dur_str = f"{int(self._duracion//60)}:{int(self._duracion%60):02d}"
        info_lineas.insert(0, f"  Duracion total: {dur_str}  |  Archivo: {os.path.basename(self.ruta)}")
        self.after(0, lambda t="\n".join(info_lineas): self.var_info.set(t))
        self.after(0, lambda: self.var_dur.set(dur_str))
        self.after(0, lambda: self.slider.config(to=max(1, self._duracion)))

        # Extraer paquetes PTS (max 400 para no saturar)
        # Nota: "-select_streams a:0,v:0" con coma falla en Windows;
        # se leen todos los streams y se filtran en Python.
        cmd_pts = ["ffprobe", "-v", "quiet", "-print_format", "json",
                   "-show_packets", "-read_intervals", "%+#400",
                   self.ruta]
        paquetes = []
        try:
            res2 = subprocess.run(cmd_pts, capture_output=True, text=True, timeout=30)
            if res2.stdout.strip():
                data2 = json.loads(res2.stdout)
                todos = data2.get("packets", [])
                paquetes = [p for p in todos
                            if p.get("codec_type") in ("audio", "video")]
            else:
                # stdout vacio: intentar sin -read_intervals
                cmd_pts2 = ["ffprobe", "-v", "quiet", "-print_format", "json",
                            "-show_packets", self.ruta]
                res3 = subprocess.run(cmd_pts2, capture_output=True, text=True, timeout=60)
                if res3.stdout.strip():
                    data3 = json.loads(res3.stdout)
                    todos = data3.get("packets", [])
                    paquetes = [p for p in todos
                                if p.get("codec_type") in ("audio", "video")][:400]
        except Exception as e:
            paquetes = []
            self.after(0, lambda msg=str(e): self.var_info.set(
                self.var_info.get() + f"\n  [Error extrayendo PTS: {msg}]"))

        self._pts_data = paquetes

        # Mostrar tabla
        cabecera = (f"  {'#':>4}  {'Stream':>8}  {'Codec_type':>12}  "
                    f"{'PTS':>14}  {'DTS':>14}  {'pts_time':>10}  {'size':>8}\n")
        cabecera += "  " + "-" * 76 + "\n"
        filas = [cabecera]
        for i, p in enumerate(paquetes[:200]):
            stream   = p.get("stream_index", "?")
            ctype    = p.get("codec_type", "?")
            pts      = p.get("pts", "N/A")
            dts      = p.get("dts", "N/A")
            pts_time = p.get("pts_time", "?")
            size     = p.get("size", "?")
            filas.append(
                f"  {i:>4}  {str(stream):>8}  {ctype:>12}  "
                f"{str(pts):>14}  {str(dts):>14}  {pts_time:>10}  {str(size):>8}\n")

        self.after(0, self._escribir_tabla, "".join(filas))
        self.after(0, self._dibujar_pts_grafica, paquetes)

    def _escribir_tabla(self, texto):
        self.area_pts.config(state="normal")
        self.area_pts.delete("1.0", "end")
        self.area_pts.insert("end", texto)
        self.area_pts.config(state="disabled")

    def _dibujar_pts_grafica(self, paquetes):
        try:
            import matplotlib
            matplotlib.use("TkAgg")
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
            import numpy as np
        except ImportError:
            return

        audio_pts = []
        video_pts = []
        for p in paquetes:
            try:
                t = float(p.get("pts_time", -1))
            except (ValueError, TypeError):
                continue
            if t < 0:
                continue
            if p.get("codec_type") == "audio":
                audio_pts.append(t)
            elif p.get("codec_type") == "video":
                video_pts.append(t)

        fig = Figure(figsize=(9, 1.6), facecolor="#181825")
        ax  = fig.add_subplot(111, facecolor="#1e1e2e")

        if video_pts:
            ax.scatter(video_pts, [1] * len(video_pts),
                       marker="|", s=200, color="#89b4fa", linewidths=0.8,
                       label=f"Video ({len(video_pts)} pkts)")
        if audio_pts:
            ax.scatter(audio_pts, [0] * len(audio_pts),
                       marker="|", s=200, color="#f38ba8", linewidths=0.8,
                       label=f"Audio ({len(audio_pts)} pkts)")

        ax.set_yticks([0, 1])
        ax.set_yticklabels(["Audio", "Video"], fontsize=8, color="#cdd6f4")
        ax.set_xlabel("PTS (segundos)", color="#6c7086", fontsize=8)
        ax.set_title(
            "Distribucion de paquetes PTS en el contenedor — intercalado A/V",
            color="#cdd6f4", fontsize=8, pad=4)
        ax.tick_params(colors="#6c7086", labelsize=7)
        # Solo mostrar leyenda si hay artistas etiquetados
        handles, labels = ax.get_legend_handles_labels()
        if handles:
            ax.legend(fontsize=7, labelcolor="#6c7086",
                      facecolor="#313244", edgecolor="#45475a",
                      loc="upper right")
        for sp in ax.spines.values(): sp.set_edgecolor("#313244")
        fig.tight_layout(pad=0.8)

        # Linea de posicion actual (referencia)
        self._ax_pts = ax
        self._fig_pts = fig

        canvas = FigureCanvasTkAgg(fig, master=self.frame_grafica)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        self._canvas_pts = canvas

    def _toggle_play(self):
        if self._reproduciendo:
            self._reproduciendo = False
            self.btn_play.config(text="▶  Reproducir", bg="#a6e3a1")
            if self._job_after:
                self.after_cancel(self._job_after)
        else:
            if self._pos_seg >= self._duracion > 0:
                self._pos_seg = 0.0
            self._reproduciendo = True
            self.btn_play.config(text="⏸  Pausar", bg="#f9e2af")
            self._tick()

    def _tick(self):
        if not self._reproduciendo:
            return
        if self._duracion > 0 and self._pos_seg >= self._duracion:
            self._reproduciendo = False
            self.btn_play.config(text="▶  Reproducir", bg="#a6e3a1")
            return
        self._pos_seg += 0.1
        self._actualizar_pos()
        self._job_after = self.after(100, self._tick)

    def _actualizar_pos(self):
        m = int(self._pos_seg // 60)
        s = int(self._pos_seg % 60)
        self.var_pos.set(f"{m}:{s:02d}")
        if self._duracion > 0:
            self._slider_interno = True
            try:
                self.slider.set(self._pos_seg)
            finally:
                self._slider_interno = False

    def _on_slider(self, valor):
        if self._slider_interno:
            return
        try:
            self._pos_seg = float(valor)
            m = int(self._pos_seg // 60)
            s = int(self._pos_seg % 60)
            self.var_pos.set(f"{m}:{s:02d}")
        except (ValueError, Exception):
            pass

    def _ir_inicio(self):
        self._pos_seg = 0.0
        self._actualizar_pos()
        if self._reproduciendo:
            self._reproduciendo = False
            self.btn_play.config(text="▶  Reproducir", bg="#a6e3a1")


# ══════════════════════════════════════════════════════════════════
# PUNTO DE ENTRADA
# ══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    root = tk.Tk()
    app = MultimediaAnalyzerApp(root)
    root.mainloop()