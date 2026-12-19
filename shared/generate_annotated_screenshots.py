"""Capture five distinct, annotated views per order using Playwright and local Edge."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
ORDERS_DIR = ROOT / "orders"
DELIVERY = ROOT / "交付截图总库"
WORK = ROOT / ".qa"
if (WORK / "deps/playwright").exists():
    sys.path.append(str(WORK / "deps"))
from playwright.sync_api import sync_playwright

# Each entry describes the actual visible state, without claims about test scores.
# Commands: #selector, text substring, @scroll position, select=index, /route, file.
VIEWS = {
 1: ("客流风险监测", "广场热力图|稀疏客流|预警阈值设置|双区域客流对比|出入口变化", ["","稀疏客流","#settings","双区域对比","出入口变化"]),
 2: ("街区交通研判","步行街路口|第二组抓拍|第三组抓拍|禁行区绘制工具|移动端统计",["","#next","#next;#next","#draw","M"]),
 3: ("跌倒风险监测","监测画面与检测设置|动作样本切换|事件抓拍与记录|历史事件详情|移动端监测",["","#source=8","@600","查看记录","M"]),
 4: ("肢体冲突复核","峰值与前后帧|多人冲突|朋友打闹|街头表演|拥抱对照",["","多人冲突","朋友打闹","街头表演","拥抱"]),
 5: ("异常聚集监测","人数突增|持续滞留|白名单场景|人数变化与判定条件|区域框选",["","#scene=1","#scene=2","@600","#draw"]),
 6: ("道具识别复核","标注与置信度|局部放大|样本原图|对照样本 11|样本 05",["","#zoom","#original","!11","!05"]),
 7: ("跨镜轨迹","儿童示意案例|行李箱路径|电动车路径|地图放大|第二机位抓拍",["","遗落蓝色行李箱","白色折叠电动车","!+","CAM-02"]),
 8: ("特殊装束与包裹提示","值班时段与开关|超大包裹演示|普通口罩对照|地面静置大件|短暂停留",["","超大包裹","!普通口罩","地面静置大件","短暂停留"]),
 9: ("抓拍图片检索","描述与筛选条件|蓝色电动车|红色行李箱|示例描述库|候选图片列表",["","骑蓝色电动车","拉红色行李箱","全部 10 条","@850"]),
 10: ("统一预警看板","街区态势|车辆穿行提示|复核流水|风险等级筛选|移动端提示",["","车辆穿行步行区","#logs","#level=2","M"]),
 11: ("豚豚互助","互助协商|隐私守护|担保结算|需求匹配|豚豚日记",["","隐私守护","担保结算","需求匹配","豚豚日记"]),
 17: ("陶仙居鱼籽炸酱面","顾客点单与分类菜单|手机扫码点单端|后厨收单与出餐看板|店主改价与售罄管理|大字模式与打包餐单",["/","/mobile","/kitchen","/admin","/;#bigger;!打包;@380"]),
 18: ("陶仙居店主账本","语音记账|账目流水与新增表单|经营报表|明日备料|手机记账",["","账目流水;记一笔","经营报表","!明日备料","M"]),
 19: ("门店评价回复","评价分类与回复草稿|顾客 002 评价|顾客 003 评价|顾客 004 差评|移动端概览",["","顾客 002","顾客 003","顾客 004","M"]),
 20: ("陶仙居宣传物料","门店物料总览|海报与菜单|小红书图文|鱼籽炸酱面主视觉|老街门店主视觉",["","@425","@1300","file:assets/hero_noodle.jpg","file:assets/storefront.jpg"]),
 21: ("老顾客复购助手","复购趋势与指标|优惠券核销|会员明细|到店提醒授权|顾客微信端",["","优惠券核销","@700","发送到店提醒","#guest-link"]),
 22: ("江岸街景录","主题与已保存图库|三种画风对照|印刷打样与素材来源|3D 文创样机|授权记录与导出",["","@655","@2050","@1210","@2500"]),
 23: ("老街建筑讲解","巴公房子|英文讲解|江汉关大楼|史实出处清单|手机导览",["","!EN","江汉关大楼","#bibliography","M"]),
 24: ("文化活动策划","策划案总览|报名与签到|活动海报|活动复盘|多渠道文案",["","报名与签到","活动海报","一页复盘","多渠道文案"]),
 25: ("AIGC 标识与版权自查","作品相似度复核|显式标识批量检测|隐式标识写入与核验|版权与素材来源台账|标识办法合规清单",["","显式标识批量检测","隐式标识写入与核验","版权与素材来源台账","《标识办法》合规清单"]),
 26: ("蜂鸟活动布置","UE5 风格空间效果示意|场地四视图|平面点位图|智能体与物料报价|咖啡市集空间示意",["","file:sample_deliverables/01_bagong_house_opening/four_view.png","平面图 PNG","@860","咖啡市集"]),
 27: ("蜂鸟创意报价","报价与异常复核|点位核对|标准价格|税额与大写|示例项目选择",["#theme","#theme;#pt","#theme;#pb","#theme;税额与大写","#theme;#demo"]),
 28: ("施工验收打卡","点位进度|现场打卡|打卡记录|进度详情|手机打卡",["","!现场打卡","!打卡记录","查看详情","M;!现场打卡"]),
 29: ("蜂鸟印刷出片","批量物料尺寸与出血设置|单张设计稿与 AI 出片参数|FN-001 主视觉 KV 展板|FN-002 品牌发布会海报|FN-003 活动导视立牌",["","单张设计稿快速出片","file:sample_inputs/FN-001_主视觉KV展板.png","file:sample_inputs/FN-002_品牌发布会主海报.png","file:sample_inputs/FN-003_活动导视立牌.png"]),
 30: ("巷口市集","三句话开店|市集店铺画廊|示例输入|整段输入模式|手机逛市集",["","@780","#demo","#one","M;@950"]),
 31: ("企业 AI 诊断","诊断访谈|餐饮案例五维成熟度|实施报价与优先方案|行业样例报告库|方案优先级与工期预算",["","预览完整报告;@220","预览完整报告;@1240","H1350","H1560;预览完整报告;@1250"]),
 32: ("巴公房子住客助手","住客常见问题|英语服务|建筑历史问答|入住与退房问答|手机导览",["","#en","巴公房子是谁建的","几点入住和退房","M"]),
 33: ("Mark 印时间胶囊","写给十年后的自己|暖纸琥珀信笺|NFC 黑金纪念卡|晨雾青瓷与公开授权说明|手机端邮戳选择",["","#themeSelect=1;@320","NFC 黑金纪念卡;@250","M;#themeSelect=2;@1500","M"]),
 34: ("咖啡厅远程上岗","无障碍工作台|一周排班总表|岗前培训与计时|工时核算与薪资导出|高对比度模式",["","#tabBtnSchedule;@450","@580","#tabBtnSettlement;@420","#btnContrastToggle"]),
}

def settle(page):
    if ":8005/" in page.url:
        # Live counter polls continuously, so wait for its populated controls.
        page.wait_for_selector("#scene option:nth-child(3)",state="attached")
        page.wait_for_timeout(1200)
    else:
        page.wait_for_load_state("networkidle", timeout=30000)
    page.evaluate("async()=>{await document.fonts.ready; await Promise.all([...document.images].filter(i=>i.src && i.loading!='lazy').map(i=>i.decode().catch(()=>{})))}")
    page.wait_for_function("""()=>document.body.innerText.trim().length>20 &&
        [...document.styleSheets].some(s=>s.cssRules.length>2) &&
        !document.querySelector('#saig-hud.show')""",timeout=12000)


def capture(browser, n, cmd, path):
    mobile = cmd.startswith("M")
    height = int(cmd.split(";")[0][1:]) if cmd.startswith("H") else 900
    page = browser.new_page(viewport=dict(width=430 if mobile else 1440,height=height))
    page.set_default_timeout(5000)
    errors, responses = [], []
    page.on("pageerror",lambda e:errors.append(str(e)[:160]))
    page.on("response",lambda r:responses.append([r.status,r.url.split("?")[0][:140]]) if r.url.startswith("http") else None)
    page.on("requestfailed",lambda r:errors.append(r.failure+" "+r.url[:100]) if r.failure!="net::ERR_ABORTED" else None)
    try:
        parts = cmd.split(";")
        route = parts.pop(0) if cmd.startswith("/") else "/"
        page.goto(f"http://127.0.0.1:{8000+n}{route}",timeout=18000)
        if n != 5:
            settle(page)
        else:
            page.wait_for_timeout(1500)
        for action in parts:
            if not action or action=="M" or action.startswith("H"):
                continue
            if action.startswith("@"):
                page.evaluate("y=>window.scrollTo({top:y,behavior:'instant'})",int(action[1:]))
            elif action.startswith("#"):
                selector,sep,index=action.partition("=")
                loc=page.locator(selector)
                if sep:
                    loc.select_option(index=int(index))
                else:
                    loc.click()
            else:
                page.get_by_text(action.lstrip("!"),exact=action.startswith("!")).filter(visible=True).first.click()
            page.wait_for_timeout(300)
        if n==5:
            page.wait_for_timeout(1200)
            if "暂停" in page.locator("#pause").inner_text():
                page.locator("#pause").click()
        settle(page)
        page.mouse.move(1,1)
        page.wait_for_timeout(350)
        page.screenshot(path=path,animations="disabled",timeout=15000)
        errors.extend(r for r in responses if r[0]>=400)
        if errors:
            raise ValueError(errors)
        return responses
    finally:
        page.close()


def annotate(n,src, dest, code, i, title, detail, accent):
    with Image.open(src) as raw:
        im=ImageOps.contain(raw,(1440,900),Image.Resampling.LANCZOS).convert("RGB")
    out=Image.new("RGB",(1440,1058),(15,23,42))
    out.paste(im,((1440-im.width)//2,74+(900-im.height)//2))
    d=ImageDraw.Draw(out)
    def label(x,y,t,size,col="white"):
        d.text((x,y),t,font=ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc",size),fill=col)
    d.rectangle((0,0,1440,5),fill=accent)
    d.rounded_rectangle((24,17,221,59),9,fill=accent)
    label(36,23,f"{code}  ·  {i:02} / 05",21)
    label(244,18,title+"   /   "+detail,26)
    label(1250,25,"SAIG   ·   现场演示",17,"#b6c5d8")
    d.rectangle((0,974,1440,976),fill=accent)
    label(30,1000,NOTES[n][i-1] if n in NOTES else detail,21,"#e2e8f0")
    dest.parent.mkdir(parents=True,exist_ok=True)
    out.save(dest,compress_level=3)


NOTES = {
 1:"结合热力图和右侧趋势观察客流分布。|对照稀疏样本中的人数和风险等级。|查看各级风险的触发条件，本次未保存修改。|对照两个区域内的人群密度与位置。|观察出入口附近的人群分布和计数线。",
 2:"分别查看机动车、非机动车和行人统计。|切换抓拍样本，核对车辆位置和禁行区。|查看另一处道路布局下的通行情况。|在画面中指定需要关注的步行区域。|小屏查看分类计数和当前样本。",
 3:"左侧播放合成场景，右侧设置持续时间等检测条件。|从内置序列选择动作样本，比较不同姿态。|按时间查看历史事件、持续时长与人工结论。|结合历史抓拍核对事件发生时的姿态。|小屏查看监测区域和检测控制项。",
 4:"下方时间轴保留峰值前后的动作，方便逐帧核对。|观察多名参与者的位置与动作变化。|对照正常玩闹，避免仅凭身体接触判断风险。|结合连续帧辨别舞台动作。|正常互动样本供人工对照。",
 5:"同时观察画面人数、研判人数和变化曲线。|对照人数变化与停留时间。|查看排队或表演区域的豁免设置。|对照趋势曲线和右侧触发条件。|指定白名单范围，供值班人员复核。",
 6:"将框选位置与右侧局部图对照，结果供人工复核。|放大候选区域，检查物体轮廓。|隐藏标注，核对原始场景。|从下方队列选择对照图片。|切换样本，核对局部细节与提示。",
 7:"用衣着和背包线索对照地图节点与抓拍时间。|以蓝色行李箱为目标查看沿途抓拍。|对照折叠电动车在不同机位的出现顺序。|放大街区地图查看轨迹走向。|从时间线选择机位，对照对应抓拍。",
 8:"查看值班时段与提示开关，保持原有启用状态。|查看携带大件包裹的演示片段。|日常佩戴口罩的对照场景。|比较静置物品和随身携带物品。|结合停留时长判读短暂停留样本。",
 9:"输入外观描述，结合时间与摄像头缩小范围。|按车辆颜色与地点查看候选图片。|以行李箱的外观作为检索线索。|展开内置描述，查看可选查询示例。|逐张核对抓拍时间、机位和匹配依据。",
 10:"左侧选择提示，中间定位地图，右侧查看复核信息。|选中车辆事件，对照点位和示意抓拍。|集中查阅已有复核记录。|按风险级别缩小待查范围。|在手机视口查看统计和筛选工具。",
 11:"描述求助事项，从拆解任务开始协商。|查看隐私边界与询问测试。|查看虚拟积分担保与结算流程。|按需求查看候选匹配流程。|查看角色风格和日记分享入口。",
 17:"从分类菜单选择面食、小吃和饮品，右侧核对餐单。|独立手机页面提供口味快捷选项、分类菜单与结算入口。|按待接单、制作中和已出餐分栏查看订单。|在菜品列表中查看单价、在售状态和管理操作。|放大菜单字号，切换打包方式，提交前可核对餐单。",
 18:"从语音或文字入口记账，首页汇总当天经营情况。|从流水页打开文字记账，输入收支描述后可识别内容，本次未保存。|对照经营周期、营收与成本。|结合天气与近期销量查看原料建议。|手机端提供语音入口与示例。",
 19:"先看评价分布，再逐条核对顾客原话和回复。|从列表选择第二条评价，检查对应草稿。|切换到第三条评价，查看具体反馈。|查看第四条评价中的具体问题与回复建议。|手机端先查看差评提醒和分类数量。",
 20:"按门店海报、菜单和社交图文查看物料。|并排对照两款海报与堂食菜单。|浏览社交平台图文封面和标题。|AI 辅助生成示意图，展示面条、肉酱与配料。|AI 辅助生成示意图，展示门头、灯光与街道环境。",
 21:"结合会员规模和到店趋势查看复购表现。|从快捷操作进入券码核验。|查看会员消费、复购与授权信息。|发送前核对会员授权范围，本次未发送消息。|查看顾客侧的会员服务入口。",
 22:"选择建筑主题和画风，浏览已保存方案。|对照红砖版画、民国烫金插画与水彩手绘。|查看打样文件和下方来源登记。|预览图案应用在文创产品上的效果，可切换光照与材质。|逐条核对素材类别、授权依据与导出入口。",
 23:"从建筑目录选择地标，查看年代和讲解入口。|切换英文界面，查看对应建筑介绍。|切换建筑，核对图片、年代和讲解内容。|查阅建筑相关文献与公开来源。|在手机端选择播放、语速和建筑。",
 24:"核对活动定位、执行流程与预算。|查看活动报名情况与签到操作。|预览活动视觉和报名信息。|汇总活动执行结果与反馈。|按发布渠道查看不同版本的宣传内容。",
 25:"对照上传作品和公开案例，相似度结果供人工核对。|检查作品画面上的可见标识。|查看写入元数据和读回核验的操作入口。|核对作品、作者、素材来源及授权记录。|逐项检查生成内容的标识要求。",
 26:"巴公房子开幕式方案，场地效果为设计示意，非现场实景。|从不同方向核对舞台、座席与场地关系。|按点位编号查看区域划分与通行空间。|上方可输入调整需求，下方按点位列出物料、数量与报价。|切换黎黄陂路咖啡市集，比较场地布局与预算。效果仅供参考。",
 27:"对照含税总价、物料明细和右侧待处理事项。|核对场地点位与物料报价的对应关系。|查阅核价依据，定位异常单价。|对照税率、合计与金额大写。|查看可切换的演示报价项目。",
 28:"按完成、明显不符和未打卡查看点位进度。|选择施工点位，核对参考图与现场照片。|按记录查看打卡结果与时间。|打开点位详情，对照验收信息。|移动端提供选点和现场照片入口。",
 29:"核对十项示例物料的净尺寸、出血、材质和工艺。|查看单张设计稿的上传、印刷规格与 AI 生成选项，本次未调用生图。|AI 设计原稿全幅展示，保留横版画面与标题。|AI 设计原稿全幅展示，保留竖版构图与底部信息。|AI 设计原稿全幅展示，核对导视文字和建筑背景。",
 30:"按提示介绍摊位、商品和取货方式。|浏览手作、明信片、香薰等示例摊位。|将示例内容填入表单，检查开店所需信息。|切换为整段描述，集中填写摊位信息。|在手机视口浏览市集店铺。",
 31:"选择行业并填写企业背景，开始诊断访谈。|以虚构连锁餐饮企业为例，对照诊断摘要与五维评分。|查看部署测算及优先方案的技术条件与人天估算。|分别提供餐饮、外贸五金和文创企业样例。|从优先级列表向下核对各阶段人天、单价和费用小计。",
 32:"从入住、交通和建筑历史等常见问题开始。|切换英语服务，查看外宾可用的提问入口。|查看建筑史实对应的公开资料。|选择入住和退房问题，查看服务答复。|手机端提供快捷问题与前台服务入口。",
 33:"挑选心情邮戳，右侧预览未来信笺。|切换暖纸主题，预览信纸与封缄效果。|查看纪念卡版式和未来收件年份，本次未写卡。|查看信件可见范围与下方漂流墙的公开条件。|在手机视口查看倒计时与心情选项。",
 34:"顶部集中提供大字、高对比度、朗读与语音操作。|按日期与班次查看一周人员安排。|查看培训进度与上岗时间控制。|核对工时、薪资明细与导出入口。|切换高对比度，突出文字和操作按钮。"
}

NOTES = {k:v.split("|") for k,v in NOTES.items()}
def white_ratio(path):
    from PIL import ImageChops
    with Image.open(path) as im:
        r,g,b=im.convert("RGB").split()
        return sum(ImageChops.darker(ImageChops.darker(r,g),b).histogram()[245:])/(im.width*im.height)


def metrics(path):
    from PIL import ImageChops, ImageStat
    with Image.open(path) as im:
        im.load()
        r,g,b=im.convert("RGB").split()
        white=sum(ImageChops.darker(ImageChops.darker(r,g),b).histogram()[245:])/(im.width*im.height)
        body=im.crop((0,74,im.width,im.height-84)).convert("RGB")
        sample=body.resize((180,112))
        return white, max(ImageStat.Stat(sample).stddev),hashlib.sha256(body.tobytes()).hexdigest()


def write_atomic(target,data):
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as f:
        f.write(data)
    os.replace(f.name,target)


def publish(numbers):
    import datetime
    from html import escape
    rows=[]
    seen=set()
    raw_white={}
    for n in numbers:
        folder,=ORDERS_DIR.glob(f"order_{n:02}_*")
        code="#11-#16" if n==11 else f"#{n:02}"
        dst=DELIVERY/(code.replace("#","Order_")+"_"+folder.name.removeprefix("order_"))
        title,details,commands=VIEWS[n]
        for i,(detail,cmd) in enumerate(zip(details.split("|"),commands,strict=True),1):
            name=f"0{i}_{code.replace('#','')}_annotated.png"
            staged=WORK/"stage"/folder.name/name
            log=json.loads(staged.with_suffix(".json").read_text("utf8"))
            source=folder/cmd[5:] if cmd.startswith("file:") else WORK/"raw"/name
            if not log or any(isinstance(v,list) and v[0]>=400 for v in log):
                raise ValueError(name+" 请求未通过")
            if cmd.startswith("file:") and log!=[str(source.relative_to(ROOT))]:
                raise ValueError(name+" 素材不匹配")
            accent=(37,99,190) if n<=10 else (153,65,35) if 17<=n<=21 else (14,116,115)
            annotate(n,source,staged,code,i,title,detail,accent)
            white,sd,digest=metrics(staged)
            raw_white[name]=white_ratio(source)
            if raw_white[name]>.72 or white>.72 or sd<9 or digest in seen:
                raise ValueError((name,raw_white[name],white,sd,digest in seen))
            seen.add(digest)
            rows.append((staged,folder/"screenshots"/name,dst/name,code,title,detail,white,sd,log))
    stamp=datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup=WORK/"backup"/stamp
    cards=[]
    records=[]
    for staged,local,delivery,code,title,detail,white,sd,log in rows:
        data=staged.read_bytes()
        for target in (local,delivery):
            if target.exists() and target.read_bytes()!=data:
                write_atomic(backup/target.relative_to(ROOT),target.read_bytes())
            write_atomic(target,data)
            if target.read_bytes()!=data:
                raise IOError(target)
        rel=delivery.relative_to(DELIVERY).as_posix()
        info=f"{len(log)} 个响应" if isinstance(log[0],list) else "本地原图"
        cards.append(f'<article><a href="{rel}"><img loading="lazy" src="{rel}"></a><b>{code} · {escape(detail)}</b><p>原图 {raw_white[local.name]:.2%} · 成图 {white:.2%}<br>{info}　两处一致</p></article>')
        records.append(dict(file=rel,sha256=hashlib.sha256(data).hexdigest(),white=white,source_white=raw_white[local.name],stddev=sd,sources=log))
    for folder in {p.parent for row in rows for p in row[1:3]}:
        if len(list(folder.glob("*.png")))!=5:
            raise ValueError(f"{folder} 文件数异常")
    if set(numbers)==set(VIEWS):
        html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>SAIG 截图复核</title>
<style>body{margin:3%;background:#101928;color:#f4f7fc;font:15px Microsoft YaHei,sans-serif}main{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}article{background:#1c2a40;border-radius:9px;overflow:hidden}b,p{display:block;margin:12px}p{color:#a5c6d7;font-size:13px}img{width:100%}a:hover img{opacity:.8}@media(max-width:950px){main{grid-template-columns:repeat(2,1fr)}}</style>
<h1>SAIG 交付截图复核</h1>29 组 · 145 张 · 每组 5 张 · 点击查看原图
<p>对原图和带标注成图分别计算 RGB 三通道均 ≥ 245 的像素比例，超过 72% 拦截。去掉标注栏后检查完全重复与低对比度。网页记录本次响应，本地样张记录文件来源。此检查不代表业务验收。</p><main>"""
        write_atomic(DELIVERY/"截图复核.html",(html+"".join(cards)+"</main></html>").encode())
        write_atomic(DELIVERY/"截图核验.json",json.dumps(records,ensure_ascii=False,indent=2).encode())
    print("Verified",len(rows),"pairs. Backup:",backup)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("orders",nargs="*",type=int)
    parser.add_argument("--stage",action="store_true")
    parser.add_argument("--only",type=int)
    parser.add_argument("--publish-staged",action="store_true")
    args=parser.parse_args()
    if args.publish_staged:
        publish(args.orders or sorted(VIEWS))
        raise SystemExit
    if args.only and not args.stage:
        parser.error("--only requires --stage")
    failed=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True,args=["--proxy-server=direct://","--proxy-bypass-list=127.0.0.1;localhost","--run-all-compositor-stages-before-draw","--window-size=1440,900"])
        for n in args.orders or sorted(VIEWS):
            folder,=ORDERS_DIR.glob(f"order_{n:02}_*")
            code="#11-#16" if n==11 else f"#{n:02}"
            title,details,commands=VIEWS[n]
            for i,(detail,cmd) in enumerate(zip(details.split("|"),commands,strict=True),1):
                if args.only and i!=args.only:continue
                name=f"0{i}_{code.replace('#','')}_annotated.png"
                dest=WORK/"stage"/folder.name/name
                raw=WORK/"raw"/name
                raw.parent.mkdir(parents=True,exist_ok=True)
                try:
                    if cmd.startswith("file:"):
                        raw=folder/cmd[5:]
                        log=[str(raw.relative_to(ROOT))]
                    else:
                        log=capture(browser,n,cmd,raw)
                    annotate(n,raw,dest,code,i,title,detail,(14,116,144))
                    dest.with_suffix(".json").write_text(json.dumps(log,ensure_ascii=False),encoding="utf8")
                    print(n,i,"OK",flush=True)
                except Exception as e:
                    failed.append(name)
                    print(n,i,"FAIL",str(e)[:210],flush=True)
        browser.close()
    if failed:raise SystemExit(str(failed))

    if not args.stage:
        publish(args.orders or sorted(VIEWS))
