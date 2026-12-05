"""Build the apocalyPI offline station-recovery reference (HTML and PDF)."""
from pathlib import Path
import html
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'content/library/manuals/LIB-124'
DEST.mkdir(parents=True, exist_ok=True)
SOURCES = [
('S1', 'Gilbarco Encore/Eclipse owner manual MDE-3893V, March 2026; printed p. 3-17 (PDF page 27)', 'https://docs.gilbarco.com/gold/download.cfm?doc_id=8465&warning=0'),
('S2', 'Gilbarco DQ98014-001 Issue A, 22 May 2024; printed pp. 5, 50-51, 57, 59', 'https://www.gilbarco.com/au/sites/gilbarco.com.au/files/2024-08/DQ98014-001_A%20GVR%20Dispensers%20%20Installation%20_%20Commissioning%20Manual.pdf'),
('S3', 'US DOE, Wisconsin Refueling Readiness Plan, 28 April 2015', 'https://www.energy.gov/nepa/articles/cx-100232-categorical-exclusion-determination'),
('S4', 'US EPA, Underground Storage Tank Flood Guide, EPA-510-B-20-001, August 2020', 'https://www.epa.gov/sites/default/files/2014-03/documents/ustfloodguide.pdf'),
('S5', 'Gilbarco, How to Protect Your Business from a Natural Disaster, 24 June 2021', 'https://www.gilbarco.com/us/en/resources/insights/protect-your-business-from-a-natural-disaster'),
('S6', 'Veeder-Root, How Does the Fuel Actually Get to the Nozzle?', 'https://www.veeder.com/us/blog/how-does-fuel-get-your-nozzle'),
('S7', 'Veeder-Root, Red Jacket STP platform and components', 'https://www.veeder.com/us/red-jacket-submersible-pumping-systems/the-red-jacket-stp-platform'),
]
PAGES = [
('Fuel station recovery without internet', [
('Purpose and limits', 'apocalyPI custom reference | Prepared 25 November 2026. For station operators and emergency restoration teams. This guide explains the system and how to identify the next valid recovery step. It is not a model-specific commissioning manual or proof that an abandoned site is safe.'),
('The overall approach', 'Assess the site and fuel first; identify the equipment; establish an approved backup-power arrangement; restore local control and monitoring; authorize one known product through the normal controls; verify operation before expanding service. Internet payment authorization and local fuel authorization are separate functions. A failed card transaction does not establish a failed hydraulic system. [S1, S3, S4; synthesis]'),
('Three things that must work together', 'POWER: dispenser electronics, tank-pump motor/control, local controller and monitoring. CONTROL: the dispenser must receive a valid authorization, either from its configured console or a supported standalone configuration. FUEL PATH: usable product, working pump, piping, valves, meter, hose and nozzle. A screen that lights up proves only part of this chain.'),
('First decision', 'A recent uncomplicated power outage at an intact station is a different job from restarting a flooded, burned, vandalized or long-abandoned station. Visible damage, unexplained fuel odor, liquid releases, displaced equipment, or unknown tank contents call for isolation and investigation before energizing equipment. Absence of visible damage does not prove integrity. [S4, S5]'),
('What this guide deliberately leaves to exact documentation', 'Terminal wiring, service-entry procedures, protection settings, pump priming, pressure tests, calibration and reset sequences depend on the installed model and site design. Do not substitute a generic jumper, default password or repeated reset for that information. Record the fault and locate the correct manual.')]),
('Understand the system', [
('Fuel path - common pressure-fed station', 'Underground storage tank -> submersible turbine pump (STP) -> pressurized product line -> dispenser valve/filter/meter -> hose -> nozzle. The motor that moves the fuel can be in the tank, some distance from the dispenser. Veeder-Root describes this arrangement explicitly. [S6]'),
('Control path - conceptual, not a wiring diagram', 'Cashier console/POS -> forecourt communications -> dispenser controller -> product request -> tank-pump controller and motor. Emergency-stop and leak-protection arrangements may interrupt operation at several points. The exact sequence and electrical interfaces vary by station. [S1, S7; synthesis]'),
('Other arrangements', 'Some installations use a suction pump in the dispenser rather than an STP in the tank. Blenders can depend on more than one base product. Vapor-recovery equipment, satellite diesel dispensers and variable-speed pumps add dependencies. Identify the actual layout before deciding which circuits and tanks a single nozzle needs. DQ98014-001 documents both suction and STP configurations. [S2]'),
('Internet versus local communications', 'The wide-area link generally serves payment/remote services; the local forecourt link controls fueling positions. Losing one does not necessarily lose the other. A local console might still authorize a manually handled transaction, subject to its configured capabilities. Do not assume every POS can boot, log in or close transactions without remote services. [S1; operational inference]'),
('Inventory is not integrity', 'An automatic tank gauge (ATG) can report levels, water and alarms depending on fitted sensors and configuration. A level reading alone does not certify clean fuel, sound piping or a working leak detector. Read each alarm rather than treating a normal display as permission to operate. [S4, S7]')]),
('Assess and document before starting', [
('Site survey', 'Identify the emergency fuel shutoff and exits. Keep the public and vehicles away during assessment. Look for spill evidence, impact damage, displaced dispensers, damaged hoses, flooded equipment and compromised wiring. Do not enter tanks, sumps or other confined spaces. Keep ignition sources away from suspected vapor areas.'),
('Post-flood requirements', 'EPA calls for power off during initial inspection, evaluation of pad/tank movement, inspection of containment and connections, measurement of product and water, and removal of contamination with appropriate technical help. Flood recovery may require testing and repairs before return to service. An apparently dry dispenser does not clear underground components. Use the full EPA guide for the event-specific assessment. [S4]'),
('What evacuation may have changed', 'Gilbarco disaster preparation includes removing equipment power and manually tripping shear valves. Consequently, restored electricity may coexist with a deliberately closed product path. Its recovery guidance calls for technician/electrician checks and rejects reuse of fully submerged equipment without refurbishment/testing. Valve inspection and restoration belong to the applicable service procedure. [S5]'),
('Collect identifiers', 'Record station/site contact, dispenser maker/model/serial/firmware, console model, forecourt interface, tank-gauge model, tank-to-grade map, tank-pump/controller model, pump motor voltage/phase/frequency/current and generator/transfer equipment ratings. Photograph labels only from safe accessible positions. Do not open energized cabinets to obtain a label.'),
('Fuel quality and capacity', 'Establish tank contents and usable quantity from records and a competent assessment. Age alone does not determine fitness; water, sediment, wrong-product mixing and ethanol phase separation can make fuel unusable. A blended grade may remain unavailable when only one of its base stocks is usable. Do not run an unknown or empty tank simply to see whether fuel appears.')]),
('Restore power as a designed system', [
('Start with the transfer arrangement', 'Find an existing generator inlet, transfer switch, load schedule and site electrical drawings. A qualified electrician must establish utility isolation, compatible supply and the correct bonding/grounding arrangement. Never feed a building through an ordinary outlet. Keep generator exhaust and ignition sources away from fueling vapor areas and building openings.'),
('A real preparedness example', 'DOE documented a Wisconsin project proposing generator prewiring and transfer switches at about 175 fueling stations. Its stated purpose was emergency refueling; utility isolation prevents backfeeding. This demonstrates a planned engineering solution, not compatibility of an arbitrary portable generator with any station. [S3]'),
('A manufacturer limitation that matters', 'Gilbarco\'s 2021 disaster article advises using emergency generators only for lighting, warning of damage to electronics. That broad warning and the DOE program cannot be resolved into a universal approval. Obtain equipment-specific acceptance for the power source, quality and connection before feeding fuel equipment. [S5, S3]'),
('Sizing worksheet', 'List every required load: tank motor(s), pump controls, dispenser electronics, vapor recovery, forecourt interface, POS, ATG/leak detection and essential safety equipment. Record voltage, phase, frequency, full-load current, starting demand and simultaneous operation. Include starting performance and output regulation, not just advertised peak watts. A one-nozzle plan may still require two tank pumps for a blend.'),
('Technical example - do not reuse as a site rating', 'DQ98014-001 p. 59 lists a 230 V single-phase suction motor at 7.0 A for one fuel module and 12.5 A for two or more. The one-module apparent load is 230 x 7 = 1,610 VA before other loads or starting allowance. This is not generator size, real watts, or an external STP rating. The manual makes the installed nameplate decisive. [S2; arithmetic]')]),
('Restore authorization and test carefully', [
('Preferred route: retain normal local control', 'After technical clearance and stable compatible power, boot the monitoring and local control equipment using the station procedure. Read faults; verify fueling-position communications and product mapping. With operator credentials, use the console\'s supported manual/prepay/cash workflow if it is available offline. Keep a written issue log if electronic records cannot be retained. A payment network outage is not a reason to bypass a safety lockout.'),
('Documented example: Encore/Eclipse', 'MDE-3893V p. 3-17 describes console operation with cashier authorization and also standalone operation without console participation. For an already configured pre-authorized standalone unit, its normal sequence is nozzle removal/handle lift if fitted, grade selection as required, dispensing and nozzle return. The owner manual describes operation; it does not establish the configuration procedure for every revision. [S1]'),
('Documented example: a regional GVR configuration', 'DQ98014-001 pp. 50-51 identifies operating-mode parameter 24: option 1 is corporate 2-wire, 2 is standalone, and 9/10 are Australian protocol variants. This is a documentation locator, not a universal Encore/Passport instruction. Match the model, software and regional configuration. Trained service personnel should preserve the original setup and follow the matching commissioning procedure. [S2]'),
('First supervised dispensing', 'After the site\'s commissioning checks pass, select one identified product/position and a suitable receiving vehicle or approved container under the operating procedure. Keep a person at the controls and observe for leaks, errors and abnormal behavior. Confirm normal start, metering, stop and nozzle return. Emergency-stop and protection verification must follow the site service procedure. Stop on a fault; do not repeatedly restart into it.'),
('Operating records', 'Record starting tank levels/water assessment, alarms, totalizers, product/position, amount issued, recipient, time, generator status and any faults. Preserve settings and totals before configuration changes. Increase service only after the first controlled operation and required checks succeed. At shutdown, close transactions, record totals and follow the generator/transfer shutdown sequence.')]),
('Symptoms and next checks', [
('Dispenser screen is dark', 'Possible areas: supply, isolation, local power supply, damaged electronics. Read accessible status indicators and the site circuit schedule. An electrician diagnoses supply problems; do not open a live dispenser to hunt for power.'),
('Screen works; all positions report offline', 'Possible areas: forecourt controller/interface power, local communications, controller startup or configuration. Determine whether the local interface is actually online before blaming internet or changing dispenser modes.'),
('Card rejected; local controller sees the position', 'Possible area: payment service rather than fuel hardware. Use only an offline transaction method supported by that station\'s console and operating plan. Manual authorization may be available; it is not guaranteed.'),
('Authorized, but no fuel', 'Possible areas: tank-pump supply/control, protective shutdown, unavailable base product, deliberately isolated valve or hydraulic fault. Record exact alarms and product selection. A tank-pump hum is not proof of pressure or safe operation. Service checks are model-specific.'),
('One product or grade fails', 'Investigate that product\'s tank, pump, valve/filter and blending dependencies. A nozzle marked with a grade may require a combination of two stocks; compare the actual tank/grade map.'),
('Very slow flow or a brief trickle', 'Possible areas include a restriction, water-sensitive filter response, pressure problem or line leak detector response. Treat this as a symptom requiring diagnosis. Forcing a leak detector open or removing filtration can turn a warning into a fuel release or contaminated delivery.'),
('Breakers trip or controls reboot when the motor starts', 'Possible areas: generator transient capacity, voltage drop, incorrect supply, wiring fault or motor problem. Stop the attempt and obtain electrical diagnosis. Repeated resetting and oversized breakers are not recovery methods.'),
('Alarm, visible leak or unexpected fuel/water condition', 'Stop dispensing and follow the emergency isolation procedure. Record the alarm and location for repair. Restart only after the cause is resolved and required tests pass. These rows are diagnostic possibilities, not diagnoses.')]),
('Field worksheet and sources', [
('Before a future outage', 'Keep a paper station recovery packet: one-line diagram; generator/transfer instructions and approved ratings; emergency shutoff map; tank/product map; equipment models and exact manuals; authorized local access procedure; configuration backup; technician contacts; recent test results; blank issue log. Store access credentials separately from the public library.'),
('Site record - copy and complete', 'Site/date/team: ______________________________<br/>Dispenser / firmware / console: ______________________________<br/>STP/controller / ATG: ______________________________<br/>Tank -> product -> position mapping: ______________________________<br/>Required V / phase / Hz / starting load: ______________________________<br/>Approved source / transfer / electrical clearance: ______________________________<br/>Fuel/water/containment checks and alarms: ______________________________<br/>Authorization route / original settings saved: ______________________________<br/>Initial operation / stop checks / faults: ______________________________'),
('Evidence and offline scope', 'Bracketed references identify publisher evidence; other procedural connections are editorial synthesis. Supporting PDFs in this folder are separately labeled by source ID. External links require internet; the custom HTML and PDF do not. This guide does not certify a station or replace its exact manuals. No access codes or protective-circuit bypass instructions are included.'),
('Source register', '<br/>'.join(f'<b>{sid}</b> {html.escape(title)}<br/><link href="{html.escape(url, quote=True)}">Publisher source</link>' for sid,title,url in SOURCES)),
])]

styles=getSampleStyleSheet()
styles['BodyText'].fontSize=10
styles['BodyText'].leading=14
styles['BodyText'].spaceAfter=8
styles['Heading1'].textColor=colors.HexColor('#173b48')
styles['Heading2'].fontSize=12
styles['Heading2'].spaceBefore=9
styles['Heading2'].spaceAfter=5
story=[]
for i,(title,sections) in enumerate(PAGES):
    if i: story.append(PageBreak())
    story.append(Paragraph(title,styles['Heading1']))
    for heading,body in sections:
        story.extend([Paragraph(heading,styles['Heading2']),Paragraph(body,styles['BodyText'])])
def footer(c,d):
    c.setFont('Helvetica',8); c.setFillColor(colors.HexColor('#53636b'))
    c.drawString(42,25,'apocalyPI | Fuel station recovery | 25 Nov 2026')
    c.drawRightString(570,25,str(d.page))
pdf=DEST/'fuel-station-offline-recovery.pdf'
SimpleDocTemplate(str(pdf),pagesize=(612,792),rightMargin=42,leftMargin=42,topMargin=36,bottomMargin=42,title='Fuel station recovery without internet',author='apocalyPI custom reference').build(story,onFirstPage=footer,onLaterPages=footer)
parts=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Fuel station recovery without internet</title><style>body{font:18px/1.6 system-ui;max-width:850px;margin:2em auto;padding:0 1em;color:#20343c}h1,h2{color:#173b48}section{border-top:2px solid #ccd9dd;margin-top:2em}a{overflow-wrap:anywhere}</style><p><a href="../../index.html">Library index</a> | <a href="fuel-station-offline-recovery.pdf">Printable PDF</a></p>']
for title,sections in PAGES:
    parts.append('<section><h1>'+html.escape(title)+'</h1>')
    for heading,body in sections:
        parts.append('<h2>'+html.escape(heading)+'</h2><p>'+body.replace('<link href=','<a href=').replace('</link>','</a>')+'</p>')
    parts.append('</section>')
parts.append('<h2>Local supporting documents</h2><ul>'+''.join(f'<li><a href="{name}">{label}</a></li>' for name,label in [('S1-encore-eclipse-owner.pdf','S1: Encore/Eclipse owner manual'),('S2-gvr-installation-commissioning.pdf','S2: GVR installation and commissioning'),('S4-epa-ust-flood-guide.pdf','S4: EPA flood guide')])+'</ul></html>')
(DEST/'index.html').write_text('\n'.join(parts),encoding='utf-8')
print(pdf)

