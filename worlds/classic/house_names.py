"""What a house is called on its door. The old games never said it, so it is written here by who lives in it.

A house takes the name of the first script in the list that one of its residents runs.
"""
NAMES = {
    'fallout-1': dict(
        # Shady Sands and the Khans
        aradesh='Town Hall', razlo="Razlo's House", ian='Guard House', garl="Khans' Headquarters",
        # Junktown
        gizmo="Gizmo's Casino", neal='The Skum Pitt', morbid="Doc Morbid's Clinic", killian="Darkwater's General Store",
        marcelle='The Crash House', jtgengrd='Guard House', genskulz="Skulz' Hideout",
        # The Hub
        demetre='Crimson Caravan', kane='The Maltese Falcon', butch='Far Go Traders', staple='Hub Library',
        justin='Police Station', hbeth="Beth's Weapons", lorenzo='Friendly Lending Company', irwin="Irwin's House",
        allnone="Jake's Arms", dan="Dan's Farm", gunther="Gunther's Farm", hightowr='Hightower Residence',
        hubjake="Jacob's Shop", vance="Vance's Place", missbro='Abandoned House', harold="Harold's Shack",
        loser='Derelict House', thorndyk="Children's Hospital", mstmerch='Water Merchants',
        # Necropolis
        set='Hall of the Dead', garret='Hall of the Dead', harry='The Watershed', terry="Terry's Place", hotghoul='Ruins',
        # The Boneyard
        jon="Mayor's House", smitty="Smitty's Workshop", razor="Blades' Headquarters", bygreg="Greg's House",
        blade="Blades' House", nicole="Followers' Library", gabriel='Gun Runners', regulatr="Regulators' Barracks",
        thug='Ruins'),
    'fallout-2': dict(
        # Klamath
        kcsally='Klamath Bath House', kcsajag='The Golden Gecko', kcardin='Buckner House', kcdunton="Duntons' House",
        kcslim="Slim Picket's House", kctrapr="Trappers' Cabin",
        # The Den
        dcrebecc="Becky's Casino", dctubby="Tubby's", dclara="Lara's Hideout", dcflick="Flick's", dcanna='Abandoned House',
        dcmetzge="Slavers' Guild", dcfranki="Frankie's Bar", dcmom="Mom's Diner", dcg1grd="Tyler's Hideout",
        dcslave='Slave Pen', dcsmitty="Smitty's House",
        # Modoc and the ghost farm
        mcrose="Rose's Bed & Breakfast", mcdthclw="Rose's Shed", mcfarrel="Farrel's House", mcgrisha="Grisham's House",
        mcbutchr='Slaughterhouse', mcbaltha="Balthas' Shop", mcbalwif="Balthas' House", mcslag='Farmhouse',
        # Gecko
        gcharold="Harold's Office", gcwooz='The Harp', gclumpy="Lumpy's Shack", gcgordon="Gordon's Shack",
        gcskeetr="Skeeter's Garage", gcpercy="Percy's Shop",
        # Vault City
        vclynett='Council Chamber', vccoubar='Council Lounge', vcstark='Guard Headquarters',
        vcbarkus='Servant Allocation Center', vckohl='Central Library', vcrandal='Amenities Office',
        vcmainwk='Maintenance Center', vcfarrel="Holden's Office", vcdarrow='Information Booth', vcdwnbar="Lydia's Bar",
        vccrtgrd='Guard Post', vcwalace='Customs Office', vccasidy='The Spittoon', vcharry="Harry's General Store",
        vcandy="Doc Andrew's Clinic", vced="Ed's House", rcwade='Caravan Office',
        # Broken Hills
        hcmanson='Broken Hills Jail', hcphil='Broken Hills Bar', hcchad='Caravan Office', hcdoc="Doc Holliday's",
        hcjacob="Jacob's Chemistry", hczaius="Zaius' Place", hctyphon="Typhon's House", hcprof="The Professor's House",
        hcdan="Dan's House", hceric="Eric's House",
        # New Reno
        ncliljes='The Desperado', nckitty="The Cat's Paw", ncbismen='The Shark Club', ncsalmen="Salvatore's Bar",
        ncstulit='The Jungle Gym', nccorbro='Golden Globes', ncrenesc="Renesco's Pharmacy", nceldrid='New Reno Arms',
        ncftully="Father Tully's Church", ncorvill='Wright Residence', nctray="T-Ray's Chop Shop", ncresear='The Stables',
        ncslave='Slave Quarters',
        # Redding
        rcascort="Ascorti's Ace", rclou='Malamute Saloon', rcdrjohn="Doc Johnson's Clinic", rcmarion="Sheriff's Office",
        rcmodjes="Madame Modjeska's", rcrooney="Rooney's House", rcjosh="Josh Laurance's Shop",
        rcmarge="Marge LeBarge's Office", rchakes="Hakeswill's House", rcmcgrew="Dan McGrew's Office",
        rchoffy="Hoffy's House",
        # The New California Republic
        scduppo="Duppo's Supplies", scofjack='Police Station', scelise='Ranger Headquarters', scenlone='Hubologist Church',
        schenry="Doc Henry's Lab", scdocjub="Doc Jubilee's Clinic", scdusty="Dusty's Cantina", shtandi='Hall of Congress',
        sccarlsn='Carlson Residence', scwestin="Westin's House", scsalbob='Ranch Hands', scvortis="Vortis' Slave Pen",
        scmira='Bazaar Saloon', scggcap='Guard House',
        # San Francisco
        fclaocho="Lao Chou's Shop", fcdrfung="Dr. Fung's Clinic", fcgunmer='Red 888 Guns', fcdokwrk="Dock Workers' House",
        fcdocsqa="Squatters' Shack",
        # Vault 15, Navarro and the oil rig
        bczeke="Zeke's House", bccrissy="Chrissy's House", cccook='Mess Hall', ccacon='Control Tower',
        cctech1='Maintenance Bay', ccdrill="Sergeant's Office", ccraul="Raul's Office", qcgengrd='Guard Barracks'),
}

# The quarters whose old names only count them, or say the town twice.
PLACES = {
    'New Reno': 'New Reno: Virgin Street', 'New Reno 2': 'New Reno: Second Street', 'New Reno 3': 'New Reno: Commercial Row',
    'New Reno 4': 'New Reno: East Side', 'New Reno VB': 'New Reno: Vertibird Landing', 'Den Business 2': 'The Den: East Side',
    'Den Residential 1': 'The Den: Residential', 'Broken Hills 2': 'Broken Hills: Residential',
    'Arroyo Destroyed Arroyo Bridge': 'Arroyo: Destroyed Bridge', 'NCR: Council 1': 'NCR: Council Hall',
    'San Francisco San Fran Dock': 'San Francisco: Dock', 'San Francisco San Fran Tanker': 'San Francisco: Oil Tanker',
}


def name(campaign, town, scripts):
    """The name of a house in which people with these scripts live. A nameless one is somebody's home in ``town``."""
    scripts = {s.lower() for s in scripts if s}
    return next((called for script, called in NAMES.get(campaign, {}).items() if script in scripts), f'{town} Home')
