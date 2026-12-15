"""Which FlightGear aircraft the Classfern converter builds, and how. Our own settings file (GPL v2 or later in the open-aircraft repo).
Property values are the FlightGear model properties used to evaluate the <select> conditions: a normal aircraft on wheels, no damage,
no skis/floats/bush kit, doors shut, engine stopped (the simulator shows the propeller blades or the blurred disc itself)."""
import os
# the FlightGear sources: the source/ folder of the open-aircraft repo, or another folder named in CF_FG_SRC
FG = os.environ.get('CF_FG_SRC') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'source')

SPECS = {
    'c172': {
        'title': 'Cessna 172P (c172p team, FlightGear) - shown in the Classfern simulator as the "Classfern 172 trainer"',
        'model_credit': 'c172p team: onox, ludomotico, Gilberto Agostinho, Fernando Barbosa, Wayne Bragg, Daniel Dubreuil, Jonathan Redpath, '
                        'Tuomas Kuosmanen, Anders Gidenstam, Waldo Kitty, Jonathan Schellhase, Horacio, D-ECHO, Jarl Arntzen, Benedikt Hallinger and others '
                        '(original by David Megginson); propeller blade adapted from Syd Adams and Heiko Schulz (c182s)',
        'copyright': 'Model and textures: the c172p team and contributors (FlightGear), GPL v2. Converted and repainted in Classfern colours by Classfern Ltd, 2026 (GPL v2).',
        'licence': 'GNU GPL version 2', 'source_url': 'https://github.com/c172p-team/c172p', 'commit': '66ae50bd092ab2487caea3f53fbee7640920cdb9',
        'src': FG + '/c172p', 'root_name': 'c172',
        'parts': [{'ac': 'Models/c172-common.ac', 'xml': 'Models/c172p.xml'}],
        'props': {},
        'force_show': ['Propeller', 'Propeller.Fast', 'Spinner', 'LeftWheel', 'RightWheel', 'NoseWheel'],
        'force_hide': ['PropellerCowlPlugs', 'CowlPlugs', 'Beacon', 'BeaconOffX', 'taxilight', 'landinglight', 'courtesyon-r', 'courtesyon-l', 'lighttaxi', 'lightlanding'],
        'drop': r'seat|panel|glovebox|hot ?spot|blocker|carpet|interior|courtesyoff|tie ?down|^handle$|gloveboxlock|^radi_box$|baggagedoorhandle|oilcap|oildoor|oilcompartment|fuelcompartment|wing_1C|elt|^Antenna_ADF$',
        'main_wheels': ['LeftWheel', 'RightWheel'], 'third_wheel': ['NoseWheel'],
        # the nose leg drawn as it is on the ground (strut compressed 0.12 m along its own line, as the model's compression animation does)
        'bake_move': {'objects': ['fairing1', 'NoseWheel', 'NoseWheelStrut', 'BottomLink', 'Axle', 'TopLink'], 'm': [0.034, 0.0, 0.115]},
        'channels': [(r'left-aileron-pos-norm|right-aileron-pos-norm', 'ail'), (r'elevator-pos-norm', 'elevfg'), (r'rudder-pos-norm', 'rud'),
                     (r'flap-pos-norm rotate', 'flap'), (r'^\s*spin .*\bPropeller', 'prop'), (r'spin .*(Wheel)', 'wheel')],
        'textures': {'fuselage.png': 'c172-fuselage.png', 'tail.png': 'c172-tail.png', 'wing.png': 'c172-wing.png', 'prop.png': 'c172-prop.png', 'glass-alpha.png': 'c172-glass.png'},
        'alpha_textures': ['c172-prop.png', 'c172-glass.png'], 'mask_textures': [],
        'tex_max': 2048,
    },
    'cub': {
        'title': 'Piper PA-18 Super Cub (J-3 Cub / PA-18 family by Wayne Bragg and others, FlightGear) - shown in the Classfern simulator as the "Classfern Cub"',
        'model_credit': 'Original: David Megginson (3D, FDM), Jim Wilson (instruments), Don Lavelle (3D remodel, effects, livery). Current: Erik Hofman (JSBSim FDM), '
                        'Anders Gidenstam (hydrodynamics), Gilberto Agostinho (livery), Wayne Bragg (3D, systems, variants, effects); special thanks to the c172p team',
        'copyright': 'Model and textures: Don Lavelle, Wayne Bragg, David Megginson, Gilberto Agostinho and contributors (FlightGear J3Cub package), GPL (v3 text in the package; liveries GPL v2). Converted and repainted in Classfern colours by Classfern Ltd, 2026.',
        'licence': 'GNU GPL (the package ships the GPL version 3 text; its liveries folder the GPL version 2 text)', 'source_url': 'https://github.com/wlbragg/J3Cub', 'commit': '7d9c8d34ffd24aaaab7f1448cd14573d16f3d26e',
        'src': FG + '/J3Cub', 'root_name': 'cub',
        'parts': [{'ac': 'Models/J3Cub.ac', 'xml': 'Models/J3Cub.xml'}, {'ac': 'Models/PA-18.ac', 'xml': 'Models/PA-18.xml'}],
        'props': {'sim/model/j3cub/pa-18': 1},
        'force_show': ['propeller_fast_p18'],
        'force_hide': ['cabin_rudder_cable_l', 'cabin_rudder_cable_r', 'handle_l', 'handle_r', 'window_handle', 'floor_lever_l_p18', 'floor_lever_r_p18', 'floor_lever_rear_l', 'floor_lever_rear_r', 'firewalls_p18'],
        'drop': r'seat|panel|stick|throttle|interior|placard|primer|cabin_heat|cabin_def|carb_heat|mixture|proppitch|fuel_fuel|fuel_guage|fuel_ball|fuel_selector|gps|tie_down|hot ?spot|pedal|harness|belt|trim_|magneto|switch|breaker|AltStaticAir|flap_handle|compass|headset|pilot|key|^D$|slat',
        'main_wheels': ['tyre_l', 'tyre_r'], 'third_wheel': ['tail_wheel'],
        'channels': [(r'aileron-pos-norm', 'ail'), (r'elevator-pos-norm', 'elevfg'), (r'rudder-pos-norm', 'rud'), (r'flap-pos-norm rotate', 'flap'),
                     (r'^\s*spin .*propeller', 'prop'), (r'spin .*(tyre|tail_wheel)', 'wheel')],
        'textures': {'texture.png': 'cub-texture.png', 'propeller.png': 'cub-propeller.png', 'glass-alpha.png': 'cub-glass.png', 'propeller_slow.png': 'cub-propeller-slow.png'},
        'alpha_textures': ['cub-propeller.png', 'cub-glass.png', 'cub-propeller-slow.png'], 'mask_textures': [],
        'tex_max': 2048,
    },
}
