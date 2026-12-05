"""Build the playing-card power booklet and the printable storage build guide."""
from pathlib import Path
import json
import os
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle
from reportlab.lib import colors
from pypdf import PdfReader, PdfWriter, PageObject, Transformation
import pypdfium2 as pdfium
from PIL import Image, ImageOps, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/pdf'
QA = ROOT / 'tmp/pdfs/card-guide-qa'
OUT.mkdir(parents=True, exist_ok=True)
QA.mkdir(parents=True, exist_ok=True)
if os.name == 'nt':
    font_dir = Path(os.environ['WINDIR']) / 'Fonts'
    regular, bold = 'arial.ttf', 'arialbd.ttf'
else:
    font_dir = Path('/usr/share/fonts/truetype/dejavu')
    regular, bold = 'DejaVuSans.ttf', 'DejaVuSans-Bold.ttf'
for name, file in [('Arial', regular), ('Arial-Bold', bold)]:
    pdfmetrics.registerFont(TTFont(name, str(font_dir / file)))
pdfmetrics.registerFontFamily('Arial', normal='Arial', bold='Arial-Bold', italic='Arial', boldItalic='Arial-Bold')

# Power-only field edition. Each card is kept short enough for 10-point text.
CARDS = [
('Two kinds of power', [
 '<b>Pi:</b> steady 5 V DC. Aim for 2 A output; at least 1.2 A is recommended. More amps are OK. More volts can destroy it.',
 '<b>Monitor:</b> AC matching its INPUT label: voltage and Hz. Use its normal AC cord.',
 'A battery supplies DC. An <b>inverter</b> turns battery DC into AC for the monitor.',
 '<b>Cutting a cord does not change voltage or turn DC into AC.</b>'
]),
('Choose a power source', [
 '<b>Charged power station or UPS:</b> AC for monitor; USB for Pi, or add a USB wall charger. Page 7.',
 '<b>Vehicle or battery:</b> 5 V USB adapter for Pi; inverter for monitor. Pages 4-6.',
 '<b>Fuel generator:</b> AC for both, with USB wall charger for Pi. Page 8.',
 '<b>Solar:</b> charge storage first. Pages 9-10.',
 '<b>No USB socket?</b> Converter and splice options: pages 12-17.'
]),
('Find usable USB power', [
 'Look for a charged phone bank, jump pack, camping light or radio with <b>USB OUTPUT: 5 V</b>. Prefer 2 A or more.',
 'A USB INPUT cannot supply power. Many radio outputs are too weak.',
 'Press the output button if needed. Reject swollen, wet, leaking or hot packs.',
 '<b>This runs the Pi only.</b> A normal USB bank cannot power the monitor AC cord. It needs an AC outlet from another source.'
]),
('Use a vehicle', [
 '<b>Pi:</b> use a car-socket USB charger. Match vehicle voltage: usually 12 V; trucks may use 24 V. Output: 5 V, preferably 2 A.',
 '<b>Monitor:</b> use a compatible socket inverter, within the socket power limit. See page 6.',
 'Save enough battery to start. Unplug the Pi before engine starts or stops.',
 'Run engines outdoors, away from openings. Never in a garage.',
 '<b>No cord cutting needed.</b>'
]),
('Use a loose 12 V battery', [
 '<b>Pi:</b> use a ready-made fused battery-to-car-socket lead and 12 V USB charger.',
 'Follow lead instructions: red to +; black to -. Keep clips apart. USB output must be 5 V, preferably 2 A.',
 '<b>Monitor:</b> connect a matching inverter with its specified cables and battery fuse. Page 6.',
 'No socket lead? A fixed 5 V converter can run the Pi. Page 12.',
 '<b>Never put battery voltage straight into either cord.</b>'
]),
('Make AC with an inverter', [
 '<b>1.</b> Match INPUT to battery voltage; OUTPUT to monitor voltage and Hz. Prefer pure sine wave.',
 '<b>2.</b> With power off, use its specified cables and fuse near battery +. Follow its grounding instructions.',
 '<b>3.</b> Turn on; use its AC outlet for the monitor. A USB wall charger can power the Pi too.',
 'Stay within inverter and socket limits. Never enlarge a fuse or feed building wiring.'
]),
('Use a power station or UPS', [
 '<b>Power station:</b> enable AC for the monitor. Use suitable 5 V USB for Pi, or a USB wall charger on AC.',
 '<b>Computer UPS:</b> use outlets marked battery backup. Surge-only outlets do not work during an outage.',
 'Some UPS units cannot start without grid power. Use normal controls; do not bypass them.',
 'Watch charge and low-battery warnings. Stop before cutoff.',
 '<b>Keep both cords intact.</b>'
]),
('Use a fuel generator', [
 '<b>You need:</b> generator, fuel and 5 V USB wall charger for Pi.',
 'Run outdoors at least 20 feet from buildings, exhaust away from openings. Never in a garage or shelter.',
 'Follow start and grounding instructions. Let output settle first.',
 'Use matching AC outlets for monitor and USB charger. Keep connections dry.',
 'Never feed a building outlet. Stop and cool before refueling.'
]),
('Use a solar battery system', [
 '<b>Power station:</b> use its approved solar input and matched panel. Then page 7.',
 '<b>Separate parts:</b> panel, charge controller, battery; inverter for monitor; 5 V converter for Pi.',
 'Match controller to panel and battery type. Follow its connection order and fuse instructions.',
 'Never connect bare panel to battery or either device.',
 'Grid-tied roof solar may stop in an outage.'
]),
('Use a USB solar panel', [
 '<b>For the Pi:</b> charge a compatible USB bank from a USB charging panel.',
 'Put panel in sun; keep bank dry, shaded and cool. Follow charging instructions.',
 'Disconnect charged bank from panel, then use it to run Pi. Clouds can interrupt direct panel power.',
 '<b>For the monitor:</b> a USB-only setup does not supply AC. Use a solar power station with AC, or battery system and inverter. Page 9.'
]),
('Find other stored energy', [
 '<b>Tool pack:</b> matching adapter with adequate 5 V USB output.',
 '<b>AA cells:</b> use a complete regulated 5 V USB pack rated at least 1.2 A. A plain holder is unsafe.',
 '<b>Crank or bicycle charger:</b> charge a bank first through its proper USB charger.',
 'These run <b>Pi only</b>. Monitor still needs AC.',
 'Do not open lithium packs or join loose cells.'
]),
('Wire a 5 V converter', [
 '<b>Converter:</b> a unit that makes steady 5 V from battery power. It must cover the full battery voltage range and supply 2 A at that input.',
 'With battery disconnected:',
 '<b>Battery + → fuse → IN+</b><br/><b>Battery - → IN-</b>',
 'Use the maker\'s fuse and wire sizes. Fixed 5 V is simplest; set adjustable units before use.',
 'OUT+ and OUT- feed USB power only. Check output first: page 13.'
]),
('Check voltage before use', [
 '<b>Pi disconnected.</b> Meter: DC volts; black lead in COM, red in V. Never use A/mA sockets for this check.',
 'Black probe to OUT-; red to OUT+. Aim for <b>+5.0 V</b>. A minus sign means polarity is reversed.',
 'Check again at the cable end; page 17. Accept only <b>4.75-5.25 V</b> while running.',
 'No meter or uncertain wiring? Use an intact USB adapter. Do not guess.'
]),
('When to cut the USB cord', [
 'A converter with a USB-A socket needs <b>no cut</b>. A labeled USB-A socket with screw terminals can keep your cord intact too.',
 'If only bare 5 V output wires are available, you may splice the USB cord.',
 '<b>Unplug both ends.</b> Cut near USB-A, leaving wire on that plug. Keep the longer micro-USB half.',
 'Carefully strip outer cover. Do not nick inner wires. Identify power wires on page 15.'
]),
('Identify the USB wires', [
 '<b>Do not trust colors alone.</b> Red is often +5 V; black is often GND (minus).',
 'With all power off, plug the saved USB-A end into a <b>labeled USB test socket</b>. Use meter continuity to trace +5 V and GND to its cut wires.',
 'Match those same wires on the micro-USB half. Mark + and -.',
 'Cannot positively identify both? Stop. Use an intact cord and labeled USB socket.'
]),
('Join the USB power wires', [
 '<b>Disconnect battery and Pi.</b>',
 '<b>Converter OUT+</b> → identified USB <b>+5 V</b> wire.',
 '<b>Converter OUT- / GND</b> → identified USB <b>GND</b> wire.',
 'Crimp with connectors for thin wires, or solder and heat-shrink. Insulate each joint separately.',
 'Insulate data wires and shield separately. Keep them off power.',
 'Secure cord against pulling. No bare copper or twist-only joints.'
]),
('Test the modified lead', [
 '<b>1.</b> Leave Pi unplugged. Fit a labeled inline micro-USB test adapter at the cable end.',
 '<b>2.</b> Power converter. Measure +5 V to GND: positive reading, near 5.0 V. Never bridge tiny contacts with probes.',
 '<b>3.</b> Power off; attach Pi. Test startup and cable-end voltage under load: 4.75-5.25 V.',
 'Stop for hot joints or restarts. Fix cable or supply; do not raise voltage. A meter can miss brief spikes.'
]),
('Keep the monitor cord AC', [
 '<b>Do not splice the monitor AC cord onto battery wires.</b> Even matching numbers on labels do not make DC into AC.',
 'Use an inverter, power station, UPS or generator with the correct AC output.',
 'For more reach, use an intact, rated extension cord. Keep any ground pin and connections dry.',
 'Replace a damaged AC cord. Do not expose live wires or open the monitor to bypass its power supply.'
]),
('Choose enough power', [
 'Inverter must handle monitor watts, any Pi charger and startup demand. Use its continuous rating, not peak.',
 'A vehicle socket has a separate power limit. Stay below it.',
 '<b>Runtime:</b> usable battery watt-hours divided by total battery-side watts.',
 'Example: 80 usable Wh / 20 W = about 4 hours. Include losses and inverter idle use in the 20 W.',
 'Lower monitor brightness to save energy.'
]),
('When power is scarce', [
 '<b>Pi resets:</b> try a stronger 5 V source, shorter lead or better joints. Never raise voltage.',
 '<b>Monitor off:</b> check AC enabled, correct voltage and enough inverter power.',
 '<b>No converter or inverter?</b> Cords and raw batteries alone cannot run this pair safely. Find the missing equipment.',
 'Save work and shut Pi down before changing supplies or battery cutoff.',
 'Recharge when able.'
]),
]

def build_cards():
    path = OUT / 'pi1b-power-playing-card.pdf'
    c = canvas.Canvas(str(path), pagesize=(180,252))
    c.setTitle('Pi 1B off grid power - playing card booklet')
    c.setAuthor('apocalyPI')
    style = ParagraphStyle('card', fontName='Arial', fontSize=10, leading=11.6, spaceAfter=5)
    title = ParagraphStyle('card-title', fontName='Arial-Bold', fontSize=14, leading=15, spaceAfter=7)
    checks=[]
    for i,(heading,blocks) in enumerate(CARDS,1):
        c.setFont('Arial',7);c.drawString(12,239,'apocalyPI  /  PI 1 MODEL B')
        y=229
        for text, sty in [(heading,title)]+[(b,style) for b in blocks]:
            p=Paragraph(text,sty); _,h=p.wrap(156,1000)
            if y-h<21: raise ValueError(f'Card {i} overflow: {y-h:.1f}: {text}')
            p.drawOn(c,12,y-h);y-=h+sty.spaceAfter
        c.setFont('Arial',7);c.drawString(12,9,'5 V USB  |  MICRO-USB INPUT');c.drawRightString(168,9,str(i))
        checks.append({'page':i,'bottom':round(y,2)})
        c.showPage()
    c.save()
    return path,checks

def build_print(cards):
    # A conventional signature, centered on portrait Letter.
    # Long-edge duplex mirrors across the vertical fold, as required.
    reader=PdfReader(cards);writer=PdfWriter();orders=[]
    total=len(reader.pages)
    assert total % 4 == 0
    sheets=total//4
    for sheet in range(sheets):
        for side,pair in enumerate([(total-2*sheet,1+2*sheet),(2+2*sheet,total-1-2*sheet)]):
            page=PageObject.create_blank_page(width=612,height=792)
            for pos,num in enumerate(pair):
                page.merge_transformed_page(reader.pages[num-1],Transformation().translate(tx=126+180*pos,ty=270))
            overlay=QA/f'overlay-{sheet}-{side}.pdf'
            c=canvas.Canvas(str(overlay),pagesize=(612,792))
            c.setFont('Arial-Bold',12);c.drawCentredString(306,715,'PLAYING-CARD POWER BOOKLET')
            c.setFont('Arial',10)
            for yy,t in [(694,'US Letter portrait | Actual size / 100% | Duplex: flip on LONG edge'),(676,'Already arranged for printing. Do not select Booklet or Multiple in the printer.'),(649,f'Sheet {sheet+1} of {sheets} - {"front" if side==0 else "back"} - pages {pair[0]} | {pair[1]}'),(216,'Cut the 5 x 3.5 inch rectangle. Keep the center fold intact.'),(198,'Nest in order: Sheet 1 outside, highest number inside. Fold and staple.'),(180,'Finished size: 2.5 x 3.5 inches. Test Sheet 1 before printing the rest.')]:
                c.drawCentredString(306,yy,t)
            c.setLineWidth(.4)
            for x in (126,486):
                for y in (270,522):
                    c.line(x-9,y,x-2,y);c.line(x+2,y,x+9,y);c.line(x,y-9,x,y-2);c.line(x,y+2,x,y+9)
            c.setDash(2,2);c.line(306,526,306,539);c.line(306,253,306,266);c.setDash()
            c.setFont('Arial',8);c.drawCentredString(306,553,'FOLD AT CENTER - DO NOT CUT BETWEEN PAGES')
            c.line(216,125,396,125);c.line(216,121,216,129);c.line(396,121,396,129)
            c.drawCentredString(306,108,'This line must measure exactly 2.5 inches (63.5 mm).')
            c.save();page.merge_page(PdfReader(overlay).pages[0]);writer.add_page(page);orders.append(pair)
    dest=OUT/'pi1b-power-playing-card-print-letter.pdf'
    writer.add_metadata({'/Title':'Pi 1B playing card booklet - Letter duplex long edge'})
    writer.write(dest)
    return dest,orders

class Guide:
    def __init__(self,path):
        self.c=canvas.Canvas(str(path),pagesize=(612,792));self.c.setTitle('Pi 1B storage options and DIY build');self.page=0;self.bottoms=[]
        self.styles={
            'body':ParagraphStyle('body',fontName='Arial',fontSize=10.5,leading=14,spaceAfter=8),
            'small':ParagraphStyle('small',fontName='Arial',fontSize=9,leading=12,spaceAfter=7),
            'h':ParagraphStyle('h',fontName='Arial-Bold',fontSize=13,leading=16,spaceAfter=8),
            'title':ParagraphStyle('title',fontName='Arial-Bold',fontSize=24,leading=28,spaceAfter=15),
        }
    def start(self,title):
        if self.page:self.bottoms.append(round(self.y,1));self.c.showPage()
        self.page+=1;self.y=733
        self.c.setFont('Arial',9);self.c.drawString(44,760,'apocalyPI  /  BUILD AND PREPARATION GUIDE');self.c.drawRightString(568,760,str(self.page))
        self.p(title,'title')
        self.c.setFont('Arial',8);self.c.drawString(44,24,'Original Raspberry Pi 1 Model B | Prepared 21 November 2026')
    def p(self,text,style='body'):
        s=self.styles[style];p=Paragraph(text,s);_,h=p.wrap(524,1500)
        if self.y-h<44:raise ValueError(f'Guide overflow page {self.page}: {text[:70]}')
        p.drawOn(self.c,44,self.y-h);self.y-=h+s.spaceAfter
    def h(self,t):self.p(t,'h')
    def table(self,rows,widths):
        t=Table([[Paragraph(v,self.styles['small']) for v in row] for row in rows],colWidths=widths)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8e8')),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.4,colors.grey),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
        _,h=t.wrap(524,1000)
        if self.y-h<44:raise ValueError('Table overflow')
        t.drawOn(self.c,44,self.y-h);self.y-=h+14
    def finish(self):self.bottoms.append(round(self.y,1));self.c.save()

def build_guide():
    dest=OUT/'pi1b-storage-diy-build-guide.pdf';g=Guide(dest)
    g.start('Choose a practical protection system')
    g.p('<b>Recommendation:</b> make a small, removable shielding package inside a gasketed waterproof case. For storage where a building fire is a concern, put that entire package inside a commercially tested fire chest intended for digital media. Take the Pi out to use it.')
    g.p('No small DIY box can honestly promise unlimited EMP, fire and water protection. EMP means a strong electromagnetic pulse. Protection depends on the pulse, the enclosure seams and the cables. Fire protection needs a stated time and temperature; water protection needs a stated depth and duration.')
    g.table([
        ['Option','What it provides','Main tradeoff'],
        ['<b>DIY foil package + gasketed case</b>','Low-cost shielding approach; water and crush protection from the outer case.','Compact. No fire rating or measured EMP performance.'],
        ['<b>Tested Faraday bag + IP67 case</b>','Measured shielding is available for some bags; rated water protection from the case.','Repeatable access. Check the exact bag report and closure. No fire rating.'],
        ['<b>Either package + media fire chest</b>','Adds the chest manufacturer\'s stated fire and water protection.','Best practical combination. Larger and heavier; assembled kit has not been certified.'],
        ['<b>Specialist data safe + tested shield</b>','Lower internal fire temperatures; choose a specified data rating such as Class 125.','Strong storage option; heavy, costly and generally not backpack size.'],
    ],[148,207,169])
    g.h('Examples that show the size tradeoff')
    g.p('<b>Pelican 1050:</b> current listed inside space is about 6.31 x 3.68 x 2.75 inches. IP67 means the stated test is 1 m underwater for 30 minutes. It is a candidate for the Pi and small accessories after a fit check; it supplies neither fire protection nor EMP shielding by itself. [3]')
    g.p('<b>SentrySafe CHW20201:</b> approximately 15.4 x 14.3 x 6.6 inches outside and 20.4 lb. The manufacturer states half an hour at 1550 F, water protection up to 72 hours, and digital-media protection. Those claims do not certify a Pi, your printed shell or the combined assembly. This is a storage chest rather than a small carry case. [4]')

    g.start('DIY build with common supplies')
    g.p('This build uses ordinary packing materials for the shield and a purchased gasketed case for water protection. Adding a purchased media fire chest is the practical route to a tested fire barrier. The untested DIY layers alone have no fire or EMP rating.')
    g.h('Shopping list')
    g.p('Your printed Pi shell; heavy-duty kitchen aluminum foil; plain paper or thin cardboard; tape; two zipper bags; a small silica-gel packet; scissors; a ruler; thin closed-cell packing foam; and a rigid gasketed waterproof case. Choose a case with a published water test if submersion matters. For the fire layer, add a media-rated fire chest large enough to accept the closed case.')
    g.p('Optional: replace the foil layers with a Faraday bag whose exact model has a published shielding report. Close it exactly as instructed. Ordinary silver antistatic shipping bags and metallized snack bags are not dependable substitutes.')
    g.h('1  Fit the printed shell')
    g.p('Use a design for the <b>original Pi 1 Model B</b>, including the full-size SD card and two USB ports. B+ and later cases differ. Some early boards have different mounting arrangements; do not force screws into an unmatched design. Use insulating supports and leave clearance under the circuit board. Keep ports and ventilation accessible for operation.')
    g.h('2  Measure before buying the outer case')
    g.p('Measure the actual cased Pi <b>with its SD card fitted</b>. Add room for padding on all six sides, folded foil ends, and the accessories. As a planning example, a 100 x 75 x 40 mm shell plus 5 mm padding on each side occupies at least 110 x 85 x 50 mm, before bulky folds and accessories. Make a cardboard dummy and check the case opening, rounded corners and lid clearance. These are example dimensions, not a measured design.')
    g.h('3  Prepare the contents')
    g.p('Test a complete boot and shutdown. Turn everything off and unplug <b>all</b> cables. Put the Pi in its shell and in a zipper bag with a silica-gel packet. This inner bag is a moisture precaution, not the rated waterproof barrier. Cover any sharp projections with thin cardboard. Keep the circuit board and connector metal from touching the foil.')
    g.h('4  Make the first complete foil envelope')
    g.p('Use a fresh sheet large enough to cover every face in one piece, with several inches spare for folding. Wrap it around the insulated package. Fold each open edge over itself two or three times and press the folds flat. Tape holds the folds shut; it does not provide electrical shielding. Leave no holes or exposed ends. Do not rely on overlapping loose flaps alone. [2]')

    g.start('Finish and check the DIY build')
    g.h('5  Add a second separate envelope')
    g.p('Wrap the first foil envelope in plain paper, then make another complete heavy-duty foil envelope with its folds on different sides. The paper separates the two shields and helps protect the foil from damage. Two layers add redundancy; their performance is unmeasured. Replace torn or badly creased foil rather than trying to trust a patch.')
    g.h('6  Add accessories and close the water barrier')
    g.p('Put the foil package in the second zipper bag to protect its surface. Cushion it in the gasketed case so it cannot rattle, without putting pressure on ports or the SD card. Wrap essential electronic adapters separately, or fit them in a larger shielding package. Keep every cable entirely inside; nothing may cross the shielding closure. Keep foam, foil, hair and grit clear of the waterproof gasket. Close the latches normally.')
    g.h('7  Add the fire barrier for storage')
    g.p('Put the closed case in a media-rated fire chest, leaving its lid and seals unmodified. Follow the chest manual and check that the package fits without forcing the lid. Do not drill cable holes, glue insulation into the chest or change its seal. A metal tin, ammo can, cooking pot or flame-resistant fabric bag has no established ability to keep the Pi cool in a building fire.')
    g.h('8  Check without risking the equipment')
    g.p('<b>Water:</b> test the empty outer case with dry tissue inside, using only the maker\'s permitted depth and duration. Dry its outside before opening and inspect the tissue. This finds obvious leaks; it does not certify the case. Repeat after seal damage or contamination. Never test with the Pi inside.')
    g.p('<b>Shielding:</b> inspect the entire foil envelope and folds. A phone-call, Wi-Fi or radio test can reveal some leaks, but cannot certify EMP protection: it checks only particular signals under particular conditions. For a measured result, buy a tested enclosure or have the actual assembly professionally tested. A continuity beep alone is also insufficient.')
    g.p('<b>Fire:</b> do not flame-test the finished kit. Choose a rated chest and respect its stated limits. The outer box surviving a flame does not establish that the contents stayed cool.')
    g.h('9  Store and use')
    g.p('Store powered off, dry and away from likely fire sources. Keep a spare prepared SD card in a second location. Maintain batteries on the maker\'s schedule; a bank cannot sit indefinitely and remain ready. Protect battery terminals and keep packs away from bare foil. Never charge or run the kit inside sealed packaging. Let a cold package warm while still closed before opening to reduce condensation.')

    g.start('Power preparation and printing')
    g.h('Power for the two existing cords')
    g.p('The field booklet assumes the user already knows the equipment connections. It covers obtaining a suitable supply for the Pi USB-A-to-micro-USB cord and a normal AC monitor cord. A USB bank alone runs only the Pi. For the monitor, obtain AC from an inverter, power station, UPS or generator, matching the monitor INPUT voltage and frequency.')
    g.p('For the Pi, choose an intact 5 V USB-A output rated for 2 A or more, using a short, sound cord. Raspberry Pi lists 1.2 A as the Pi 1 Model B supply recommendation. Supply capacity is not the board\'s actual draw. Its original USB ports have their own limits; a stronger source does not remove those limits. [1]')
    g.h('Pack the parts that make the choices usable')
    g.p('Useful power equipment: charged USB bank; tested vehicle USB charger; battery-matched inverter with specified fused cables; 5 V USB wall charger; and ready-made fused battery-to-accessory-socket lead. Solar can replenish storage through the proper charging equipment. If using a bare converter, pack a meter, labeled USB test adapters, suitable connectors and insulation. Protect these adapters and the monitor you are counting on.')
    g.h('Choose fire specifications for the contents')
    g.p('A paper fire rating alone does not establish electronics survival. Seek an explicit digital-media rating, or a data safe with a suitable internal temperature and humidity limit. Even that does not automatically cover the printed shell or whole Pi assembly. Ask the supplier for the exact rating and covered contents. A lower internal temperature is more useful than an impressive exterior flame-temperature claim. [4, 5]')
    g.h('Print the playing-card booklet')
    g.p('<b>1.</b> Open <b>pi1b-power-playing-card-print-letter.pdf</b>. Print pages 1-2 as a trial: US Letter, portrait, <b>Actual size / 100%</b>, two-sided, <b>flip on long edge</b>. Turn off any automatic Booklet, Fit or Multiple-pages setting.')
    g.p('<b>2.</b> Measure the calibration line: exactly 2.5 inches (63.5 mm). Check that both sides are upright and the cut marks align. Printers vary; correct orientation or alignment before using the remaining paper.')
    g.p('<b>3.</b> Print all ten PDF sides on five sheets. Cut each outer rectangle; do not cut between the paired pages. Nest in order with Sheet 1 outside and Sheet 5 innermost, fold at the center and staple. Finished closed size is <b>2.5 x 3.5 inches (63.5 x 88.9 mm)</b>. The twenty pages use 10-point body text.')
    g.p('The separate <b>pi1b-power-playing-card.pdf</b> has individual card-size pages for on-screen reading or a print shop. It is not the home-printer imposition. For A4, center the Letter print PDF at 100% with scaling disabled and verify the calibration line. Use plain paper so the small booklet folds easily.','small')

    g.start('Power wiring reference notes')
    g.p('The field booklet includes optional low-voltage USB splicing. This is useful when a verified 5 V converter has bare output wires. A labeled USB-A socket adapter can avoid cutting the cord. Cutting changes only the connection; it supplies no voltage regulation. The monitor AC cord stays intact.')
    g.h('Converter choice and battery fuse')
    g.p('Select the converter for the battery\'s whole operating range, including charging voltage. Its usable continuous output must meet the Pi load at that input voltage and temperature; a headline amp rating is not enough. Some converters only lower voltage; AA packs may need a unit that raises and lowers it. Follow the exact manual for wiring, input capacitors, protection and cooling. [8]')
    g.p('Use a battery-side fuse close to battery positive, rated for the wire and the source fault current. Fuse size is not automatically the same as the converter output amps. An inverter needs its own specified cables and fuse. Leave large battery banks, high-voltage packs and unknown systems alone. [9]')
    g.h('Wire identity and verification')
    g.p('Common USB color coding is red for +5 V and black for GND, but unknown cables must be traced. Use a labeled test socket and continuity mode with all power disconnected. Keep the USB-A stub to identify its wires, then match the conductors at the cut. Insulate unused conductors individually. Do not treat cable braid or the outer metal shell as the power return. [10]')
    g.p('Verify polarity and voltage at the micro-USB end before connecting the Pi. Use a labeled inline test adapter so the same point can be checked under load. A source-side voltage reading can miss cable losses. A basic meter cannot rule out brief spikes. An unknown or unstable converter is unsuitable even if one reading looks right.')
    g.h('Protect the AC side')
    g.p('Choose intact, rated plug-in AC equipment. Match voltage, frequency and continuous load, allowing startup margin. Follow inverter grounding instructions; do not invent a neutral-to-ground connection or remove an earth pin. Do not modify a monitor cord to connect it to a battery, or feed an inverter into a building outlet. [11]')
    for n,title,url,note in [
      ('8','Pololu fixed 5 V regulator example','https://www.pololu.com/product/4082','Input limits and continuous-current curves vary with conditions; this is an example, not a required model.'),
      ('9','Victron Wiring Unlimited DC wiring','https://www.victronenergy.com/media/pg/The_Wiring_Unlimited_book/en/dc-wiring.html','Cable sizing, battery fault current and fuse selection.'),
      ('10','Adafruit USB-A breakout cable','https://www.adafruit.com/product/4449','Example of clearly identified USB power and data conductors.'),
      ('11','Samlex product manuals','https://samlexamerica.com/resources-support/product-documentation/','Use the exact inverter manual for cables, fuse, grounding and load limits.'),
    ]:
        g.p(f'<b>[{n}] <link href="{url}" color="black">{title}</link></b><br/>{note}','small')
    g.start('Sources and limits')
    sources=[
      ('1','Raspberry Pi computer hardware','https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#power-supply','Power-supply table, model differences and peripheral limits. The guide uses a 2 A shopping target for headroom; that is not a claim that the board draws 2 A.'),
      ('2','CISA EMP Protection and Resilience Guidelines 2019','https://www.cisa.gov/sites/default/files/publications/19_0307_CISA_EMP-Protection-Resilience-Guidelines.pdf','Supports insulation plus heavy-duty foil as a low-cost protection approach. The two-envelope packing instructions are a practical synthesis, not a CISA-certified design.'),
      ('3','Pelican 1050 official product specifications','https://www.pelican.com/us/en/product/cases/1050?sku=1050-025-110','Current listed dimensions and IP67 submersion test conditions. Verify usable fit with the actual liner and package.'),
      ('4','SentrySafe CHW20201 official product specifications','https://www.sentrysafe.com/product/CHW20201','Half-hour fire claim, 72-hour water claim, digital-media statement, size and weight. Do not substitute another model\'s rating.'),
      ('5','Phoenix Safe frequently asked questions','https://phoenixsafe.co.uk/faqs/','Explains different temperature requirements for paper, digital media and computer data. The exact safe certificate controls.'),
      ('6','MOS Equipment testing reports','https://mosequipment.com/pages/testing-certifications','Example source of shielding test reports. Check the exact bag model, closure and tested frequency range; advertising alone is insufficient.'),
      ('7','CDC carbon monoxide poisoning basics','https://www.cdc.gov/carbon-monoxide/about/index.html','Generator placement outdoors more than 20 feet from windows, doors and vents. Follow equipment instructions and keep exhaust away.'),
    ]
    for n,title,url,note in sources:
        g.p(f'<b>[{n}] <link href="{url}" color="black">{title}</link></b><br/>{note}','small')
    g.h('What has and has not been verified')
    g.p('These files were checked for page size, page count, booklet ordering, text fit and rendered appearance. No physical Pi power test, battery runtime test, water test, shielding measurement or fire test was performed. The quoted product specifications were checked on 21 November 2026. Save the exact component manuals with the offline library.')
    g.p('For the best balance, carry the small shielded waterproof package and store it inside the larger fire chest when practical. A second Pi or SD copy in another location protects against more failure modes than adding untested layers to one container.')
    g.finish();return dest,g.bottoms

def render(paths):
    for path in paths:
        doc=pdfium.PdfDocument(str(path));thumbs=[]
        for i in range(len(doc)):
            img=doc[i].render(scale=2).to_pil().convert('RGB')
            img.save(QA/f'{path.stem}-{i+1:02}.png')
            target=(360,504) if path.stem=='pi1b-power-playing-card' else (408,528)
            thumb=ImageOps.contain(img,target)
            tile=Image.new('RGB',(target[0]+16,target[1]+36),'#ddd');tile.paste(thumb,((tile.width-thumb.width)//2,22))
            ImageDraw.Draw(tile).text((8,5),f'Page {i+1}',fill='black');thumbs.append(tile)
        cols=3 if len(thumbs)>6 else 2;rows=(len(thumbs)+cols-1)//cols
        sheet=Image.new('RGB',(thumbs[0].width*cols,thumbs[0].height*rows),'#bbb')
        for i,t in enumerate(thumbs):sheet.paste(t,((i%cols)*t.width,(i//cols)*t.height))
        sheet.save(QA/f'{path.stem}-contact.png')

if __name__=='__main__':
    cards,checks=build_cards();printing,orders=build_print(cards);guide,bottoms=build_guide()
    assert len(PdfReader(cards).pages)==20
    assert len(PdfReader(printing).pages)==10
    assert sorted(n for pair in orders for n in pair)==list(range(1,21))
    for p in PdfReader(cards).pages:
        assert tuple(float(v) for v in p.mediabox[2:])==(180,252)
    render([cards,printing,guide])
    record={'outputs':[str(p) for p in [cards,printing,guide]],'card_fit':checks,'print_order':orders,'guide_bottoms':bottoms}
    (QA/'checks.json').write_text(json.dumps(record,indent=2))
    print(json.dumps(record,indent=2))
