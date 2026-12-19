"""Explainable source triage. Weights are heuristics, not calibrated probabilities."""
import io
import json
import re
import cv2
import numpy as np
from PIL import Image, ExifTags

CLASSES = ("AIGC 生成图", "相机实拍图", "工程图/平面设计图")


def provenance(data):
    with Image.open(io.BytesIO(data)) as im:
        im.load()
        fields = {str(k).lower(): str(v)[:65536] for k,v in im.info.items()
                  if isinstance(v, str) and v.strip()}
        for key in ('xmp','c2pa','comment'):
            if isinstance(im.info.get(key), bytes):
                fields[key] = im.info[key][:262144].decode('utf8','replace')
        exif = im.getexif()
        tags = dict(exif)
        if 34665 in exif:
            tags.update(exif.get_ifd(34665))
        for k,v in tags.items():
            if v:
                fields[ExifTags.TAGS.get(k, str(k)).lower()] = str(v)[:4096]
        if im.format == "JPEG":
            for marker, value in im.applist:
                if marker == "APP11" and b"c2pa" in value:
                    fields["c2pa"] = value.decode("utf8","replace")
        if im.format == "PNG":
            for key,chunk,*_ in im.private_chunks:
                if key == b"caBX":
                    fields["c2pa"] = chunk[:262144].decode("utf8","replace")
        if im.format == "WEBP":
            pos = 12
            while pos+8 <= len(data):
                size = int.from_bytes(data[pos+4:pos+8], "little")
                if data[pos:pos+4] == b"C2PA":
                    fields["c2pa"] = data[pos+8:pos+8+min(size,262144)].decode("utf8","replace")
                pos += 8 + size + size%2
        return fields


def analyze(data, bgr=None):
    if bgr is None:
        with Image.open(io.BytesIO(data)) as image:
            bgr = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)
    h,w = bgr.shape[:2]
    scale = min(1, 768/max(h,w))
    frame = cv2.resize(bgr, (max(1,round(w*scale)),max(1,round(h*scale))), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    power = np.abs(np.fft.fft2(gray-gray.mean()))**2
    radius2 = np.fft.fftfreq(gray.shape[0])[:,None]**2 + np.fft.fftfreq(gray.shape[1])**2
    hf = float(power[radius2 >= .25**2].sum()/max(1,power.sum()))
    lap = float(cv2.Laplacian(gray, cv2.CV_32F).var())
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv],[0,1,2],None,[18,8,8],[0,180,0,256,0,256])
    sparse = 1-np.count_nonzero(hist)/hist.size
    bw = float(((frame.min(2)>=245)|(frame.max(2)<=10)).mean())
    edges = cv2.Canny(gray,75,160)
    density = float(edges.mean()/255)
    lines = cv2.HoughLinesP(edges,1,np.pi/180,35,minLineLength=max(30,max(gray.shape)//10),maxLineGap=4)
    count = 0 if lines is None else len(lines)
    try:
        fields = provenance(data) if data else {}
    except (ValueError, OSError, TypeError, SyntaxError, AttributeError):
        im.load()
        fields = {}
    camera = [k for k in ("Make","Model","LensModel","ExposureTime","FNumber","ISOSpeedRatings")
              if k.lower() in fields]
    text = " ".join(k+" "+v for k,v in fields.items()).lower()
    c2pa = "c2pa" in text
    ai = [k for k in ("parameters","prompt","workflow","aigc","aigc_meta") if k in fields]
    ai += [k for k in ("ComfyUI","Midjourney","Stable Diffusion","Adobe Firefly","trainedAlgorithmicMedia","AIGC/1.0")
           if k.lower() in text]
    cad = [k for k in ("AutoCAD","Illustrator","SolidWorks","CorelDRAW","Revit") if k.lower() in text]
    direct = fingerprint(fields)
    if direct:
        category, result = direct
        if category == 0:
            ai.append(result["suspected_model"])
        elif category == 2 and not cad:
            cad.append(result["reasons"][0])
    # Weak texture votes alone should stay close. C2PA is source-neutral.
    drawing = density > .002 and ((bw > .48 and sparse > .88) or (count >= 5 and sparse > .94))
    ai_weight = 24 + 10*(lap < 150 and hf < .06) + 240*bool(ai)
    photo_weight = 25 + 10*(lap >= 150 or hf >= .06) + 65*min(4,len(camera))
    design_weight = 18 + 80*drawing + 18*(drawing and count>=4) + 260*bool(cad)
    weights = [ai_weight, photo_weight, design_weight]
    if direct:
        weights[category] = max(weights[category], max(weights)+1)
    scores = [round(100*v/sum(weights)) for v in weights]
    scores[weights.index(max(weights))] += 100-sum(scores)
    evidence = [
        "元数据线索：" + ("、".join(camera+ai+cad) or "未发现明确相机或创作工具字段") +
        ("；检出 C2PA 线索，未验签" if c2pa else "；未发现 C2PA 线索"),
        f"FFT 径向高频能量占比 {hf:.2%}，Laplacian 方差 {lap:.1f}，纹理" +
        ("较平滑" if lap < 150 and hf < .06 else "变化较强") + "，压缩与缩放也会影响该值",
        f"HSV 直方图空箱 {sparse:.1%}，近纯黑白像素 {bw:.1%}",
        f"霍夫长线段 {count} 条，锐边密度 {density:.2%}，" + ("具有线稿特征" if drawing else "线稿证据有限"),
    ]
    if not (ai or camera or cad or drawing):
        evidence.append("缺少强来源证据，三类排序仅供参考，请核对原件。")
    winner = weights.index(max(weights))
    attribution = result if direct else estimate(winner, w, h, hf, lap, hsv, count, density, power)
    return dict(predicted_class=CLASSES[winner], model_attribution=attribution, scores=dict(zip(CLASSES,scores)),
                evidences=evidence, c2pa_detected=c2pa,
                disclaimer="启发式技术初筛，百分比为相对权重，非实测准确率。元数据可变更，不替代司法鉴定或版权认定。")

MODELS = (
    (r"midjourney|\bmj\b", "Midjourney"),
    (r"dall[·\s-]?e\b|openai|chatgpt|gpt-image", "OpenAI DALL·E / GPT-Image"),
    (r"firefly", "Adobe Firefly"),
    (r"\bwan(?=\d|\b)|qwen|tongyi|dashscope|通义万相", "阿里通义万相 (Wan / Qwen-Image)"),
    (r"jimeng|doubao|seedream|bytedance|即梦|豆包", "字节豆包 / 即梦 (Seedream)"),
    (r"kling|kolors|可灵|快手可图", "快手可灵 / 可图"),
    (r"\bflux(?=\d|\b)|black forest", "FLUX.1 / Black Forest Labs"),
    (r"novelai", "NovelAI Diffusion"),
    (r"\bgoogle\b(?!\.com)|\bimagen\b|gemini|synthid", "Google Imagen / Nano Banana"),
    (r"stable diffusion|\bsdxl\b", "Stable Diffusion"),
)


def attribution(name, score, method, *reasons):
    return dict(suspected_model=name, confidence=score, method=method, reasons=list(reasons))


def fingerprint(fields):
    def direct(name, reason, category=0, score=97):
        return category, attribution(name, score, "元数据指纹", reason, "仅识别文件声明，未验证真实性。")

    params = fields.get("parameters", "")
    metadata = "\n".join(fields.values())
    if params or "negative prompt" in fields or "sampler" in fields or "steps" in fields or re.search(r"Negative prompt:|Steps:\s*\d+|Sampler:", metadata, re.I):
        model = re.search(r"\bModel:\s*([^,\n\r]{1,128})", params or metadata, re.I)
        suffix = " · "+model[1].strip() if model else ""
        return direct("Stable Diffusion (WebUI / Forge)"+suffix, "检出生成参数或采样器字段"+suffix)
    for key in ("prompt", "workflow"):
        try:
            graph = json.loads(fields.get(key, ""))
        except (ValueError, RecursionError):
            continue
        if not isinstance(graph, dict):
            continue
        if "nodes" in graph or any(isinstance(n, dict) and "class_type" in n for n in graph.values()) or (
                graph and "prompt" in fields and "workflow" in fields):
            match = re.search(r'"(ckpt_name|unet_name)"\s*:\s*"([^"]{1,256})"', metadata)
            suffix = " · "+re.split(r"[/\\]", match[2])[-1] if match else ""
            return direct("ComfyUI (Stable Diffusion / Flux)"+suffix, f"检出 {key} 节点结构"+suffix)
    if fields.get("make") and fields.get("model"):
        device = fields["make"].strip()+" "+fields["model"].strip()
        return direct(f"非 AI 生成（相机实拍：{device}）", "EXIF Make + Model："+device, 1)
    for key, value in fields.items():
        if key in ("make", "model", "icc_profile", "author", "artist", "copyright"):
            continue
        for pattern, name in MODELS:
            match = re.search(pattern, value, re.I)
            if match:
                return direct(name, f"{key} 字段包含 {match[0]}", score=95)
    if "c2pa" in metadata.lower() or "c2pa" in fields:
        if re.search("adobe", metadata, re.I) and re.search("trainedAlgorithmicMedia|generativeAI", metadata, re.I):
            return direct("Adobe Firefly", "Adobe 与 C2PA 生成式 AI 声明同时出现", score=95)
    tool = re.search("AutoCAD|Revit|Illustrator|Visio|Figma|SolidWorks|CorelDRAW", metadata, re.I)
    if tool:
        return direct("非 AI 生成（工程制图 / 矢量设计软件导出）", "检出设计软件 "+tool[0], 2)


def estimate(winner, w, h, hf, lap, hsv, count, density, power):
    method = "视觉特征初筛参考"
    texture = f"FFT 高频占比 {hf:.2%}，Laplacian 方差 {lap:.1f}"
    if winner == 1:
        return attribution("疑似相机/手机实拍", 38, method, texture, "缺少完整相机信息，无法确认设备或元数据丢失原因。")
    if winner == 2:
        return attribution("疑似 CAD 工程图 / 平面矢量设计稿", 55, method,
                           f"长线段 {count} 条，锐边密度 {density:.2%}，无法确认导出软件。")
    common = tuple(sorted((w,h))) in {(1024,1024),(896,1152),(768,1344),(1024,1792),(2048,2048)}
    smooth = hf < .06 and lap < 150
    peak = power.max()/max(1,power.sum())
    saturation = hsv[:,:,1].mean()/255
    name = "疑似扩散模型家族（Midjourney / Flux / SDXL 等）" if common and smooth else "模型未知（缺少明确指纹）"
    return attribution(name, 40 if common and smooth else 15, method,
                       f"{w}×{h}，"+("常见扩散模型画幅" if common else "画幅无明显指向"),
                       f"{texture}，频谱峰值占比 {peak:.2%}，平均饱和度 {saturation:.1%}",
                       "画幅和纹理无法区分具体模型。")


analyze_image_forensics = analyze
