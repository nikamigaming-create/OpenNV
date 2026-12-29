"""Puts every finished film, picture and package of ours into outputs/, one folder a project, under a plain name.
A name there is a second name of the same file (hard link), so nothing is stored twice."""
import os
R='D:/code/OpenNV/'; F='D:/code/ttwvr-seated-controls/'; O=F+'outputs/'; L=R+'local/'; W=L+'game-wire/shots/'; T=L+'out/'
FILMS={
'The Long Haul':[('The opening',W+'long-haul-opening.mp4'),('Truck on the open road, first trial',L+'pitch/flights/Truck trial.mp4'),
 ('The sign in the vault',W+'vault-sign.jpg'),('The yard',W+'yard.jpg'),('The vault door',W+'vault-door.jpg'),('The story map in the vault',W+'vault-map.jpg'),('The endings on the map',W+'map-endings.jpg'),
 ('The stop at work',W+'stop-works.jpg'),('Driving the cab',W+'cab-drive.jpg'),('The hatch',W+'hatch.jpg'),('Our new people',W+'new-people.jpg'),('Our outfits',W+'outfits.jpg'),('The first war on the map',W+'first-war.jpg')],
'High Water':[('Flooded Miami, first film',R+'.claude/worktrees/interesting-albattani-141faa/local/high-water/high-water-clip.mp4')],
'Pinball and arcade':[("Astr0's Funhouse, film in New Vegas",F+'pinball/build/Astr0sFunhouse-New-Vegas-film.mp4'),("Astr0's Funhouse, played on the flat screen",F+'pinball/build/Astr0sFunhouse-flat-New-Vegas.mp4'),
 ("Astr0's Funhouse, ball in play in the headset",F+'pinball/build/Astr0sFunhouse-ball-in-play.mp4'),("Astr0's Funhouse, Blender film",F+'pinball/build/Astr0sFunhouse-Blender-reel.mp4')],
'Filthy Casuals in VR':[('Everything in three minutes',O+'Filthy-Casuals-Complete-Showcase.mp4'),('Short trailer, tall',O+'Filthy-Casuals.mp4'),('Teaser, tall',O+'Filthy-Casuals-Teaser.mp4'),('A Wasteland Picture',O+'Filthy-Casuals-A-Wasteland-Picture.mp4'),
 ('The long Mojave trailer',O+'FC-Mojave-Trailer.mp4'),('The Ranger',O+'FC-Ranger.mp4'),('Mojave, one minute',O+'FC-Mojave-Showcase.mp4'),('The Crossing',O+'FC-Crossing-Exchange.mp4'),('Field report',O+'FC-Field-Report.mp4'),('Return to Goodsprings',O+'FC-Return-to-Goodsprings.mp4'),('Into VR, the opening',O+'Filthy-Into-VR.mp4'),
 ('Pool - EZ-PZ against Sunny, whole match',O+'EZ-PZ-vs-Sunny-Full.mp4'),('Pool - the Table Tour',O+'FC-Pool-Tour/Table-Tour.mp4'),('Pool - first demo',O+'Filthy-Casuals-Pool-Demo.mp4'),
 ('Robot - EZ-PZ',O+'Easy-Peasy-Robot-VR.mp4'),('Robot - EZ-PZ and Courier',O+'Bender-EZ-PZ-Robot.mp4'),
 ('Races - three couriers, six fates',O+'FC-Three-Couriers-Six-Fates.mp4'),('Races - all playable races',O+'Filthy-Casuals-Playable-Races.mp4'),('Races - super mutant and Protectron',O+'FC-Mutant-and-Protectron.mp4'),('Races - ghoul',O+'FC-Glow-Getter-Preview.mp4'),('Races - repairing a robot',O+'FC-Robot-Repair.mp4'),
 ('Riding - on Fawkes, bongos',O+'FC-Fawkes-Bongos.mp4'),('Riding - on a super mutant',O+'Filthy-Casuals-SuperMutant-Riding.mp4'),('Riding - Buttercup across the Mojave',O+'Buttercup-Mojave-Ride.mp4'),('Riding - Buttercup on the trail',O+'FC-Buttercup-Trail.mp4'),('Riding - Buttercup from your pocket',O+'FC-Buttercup-Pocket-VR.mp4'),('Riding - companions along for the ride',O+'Buckle-Up-Buttercup-Together.mp4'),
 ('Driving - vehicles and creatures',O+'Filthy-Casuals-Vehicles-Creatures-Demo.mp4'),('Driving - the bike on the road',O+'FC-QA-Terminal/Road-Test.mp4'),('Flying - vertibird, base and troops',O+'Filthy-Casuals-Vertibird-Base-Troops-Demo.mp4'),
 ('Archery',O+'Filthy-Casuals-Archery.mp4'),('Archery - the new bow',O+'Filthy-Casuals-Bow.mp4'),('Mini nukes and heavy throws',O+'FC-Heavy-Throws-All.mp4'),('Building - workshop',O+'FC-Workshop.mp4'),('Building - your own house',O+'FC-Private-House.mp4'),('Building - the road crew',O+'FC-Road-Crew.mp4'),
 ('Eyebot camera',O+'Filthy-Casuals-Eyebot-Demo.mp4'),('Two players - two games side by side',O+'Two-games.mp4'),('Dead Ringers, the fighting pit',O+'Dead-Ringers.mp4'),('Objects we built',O+'FC-Object-Gallery.mp4')],
'Older worlds':[('Fallout 1 in VR, inside New Vegas',O+'Fallout-1-in-VR.mp4'),('Fallout 2 in VR, inside New Vegas',O+'Fallout-2-in-VR.mp4'),('Fallout 1, first look',O+'Fallout-1-First-Look.mp4'),('Four Fallouts, EZ-PZ explains',O+'EZ-PZ-Four-Fallouts.mp4'),('Trailer with Ian',O+'T4WVR-Trailer.mp4'),('Opening film',O+'T4WVR-Opening.mp4'),('Playthrough',O+'T4WVR-Playthrough.mp4'),
 ('Flight over the Fallout 1 land',L+'pitch/flights/Fallout 1 World.mp4'),('Flight over the Fallout 2 land',L+'pitch/flights/Fallout 2 World.mp4'),('The Long Way Home',T+'route-2077/The-Long-Way-Home.mp4'),('Empty Country, the animals',T+'wildlife/Empty-Country.mp4'),('A ruined street in the game',T+'model-grid/street-in-game.mp4'),('The railway in the game',T+'model-grid/rails-in-game.mp4'),
 ('The Waste - under the bridge',O+'The-Waste-Fairfax.mp4'),('The Waste - west pass',O+'The-Waste-West-Pass.mp4'),('Fallout 1 from the air to the street',T+'fallout-1-from-air-to-street.jpg'),('Ruined city 1',T+'fallout-1-ruined-city-1.jpg'),('Ruined city 2',T+'fallout-2-ruined-city-1.jpg'),('Bunker, original and new',T+'brotherhood-bunker-original-and-new.jpg'),('Vault, original and new',T+'vault-overrun-original-and-new.jpg'),('Tactics robots, original and new',T+'tactics-robots-original-and-new.jpg'),('The whole world from afar',T+'whole-world-far-view.jpg')],
'Models and faces':[('All our models in 100 seconds',L+'model-gallery/OpenNV-model-montage.mp4'),('Weapons, best and worst',L+'model-gallery/OpenNV-weapons-best-and-worst.mp4'),('Weapons in the hand',L+'model-gallery/OpenNV-weapons-in-hand.mp4'),('Fists and thrown weapons',L+'weapon-models/film/finished/fists-and-thrown.mp4'),('Talking heads - The Job',T+'head-turnarounds/The-Job.mp4'),('Talking heads - Decker, original and new',T+'route-2077/Decker-Blender-wipe.mp4'),('Talking heads - Decker in the game',T+'route-2077/Decker-synced.mp4'),('The old films, then and now',T+'fallout-films-then-and-now.mp4')],
'OpenNV the program':[('Fallout 1 in OpenNV',L+'pitch/flights/Fallout 1 in OpenNV.mp4'),('Fallout 2 with the car',L+'fo2-car.mp4'),('Fallout 3 from the air',L+'show/fallout3.mp4'),('New Vegas from the air',L+'show/newvegas.mp4'),('Fallout 1 land',L+'show/fallout1.mp4'),('Fallout 2 land',L+'show/fallout2.mp4'),('Animals in the Fallout 1 desert',T+'fallout-1-wildlife-first-look.mp4')],
'Packages to install':[('Filthy Casuals 1.3.1 for the headset (Core)',O+'Filthy Casuals TTWVR 1.3.1 - Core.zip'),('Builder for Fallout 1 and 2',O+'Old-Worlds-Builder.zip')],
}
for d in ('Fighting ring','Filthy Casuals flat'): os.makedirs(R+'outputs/'+d,exist_ok=True)
for n in os.listdir(O+'Flat parts'):
    if n.endswith('.zip'): FILMS['Packages to install'].append(('Flat - '+n[:-4],O+'Flat parts/'+n))
made=missing=0
for d,rows in FILMS.items():
    os.makedirs(R+'outputs/'+d,exist_ok=True)
    for name,src in rows:
        dst=f'{R}outputs/{d}/{name}{os.path.splitext(src)[1]}'
        if not os.path.exists(src): missing+=1; print('not found',src); continue
        if os.path.exists(dst) and not os.path.samefile(src,dst): os.remove(dst)
        if not os.path.exists(dst): os.link(src,dst); made+=1
print(made,'linked',missing,'missing')
