"""Blueprint coordinates in inches. Forward +X, left +Y, bore at Z=0."""

from pathlib import Path

INCH = 0.0254
LENGTH = 29.50
BORE = 0
TOP, HEEL = 2.59, -6.58
CLIP = (14.40, 17.65, 0.55, -12.85, -1.35)
DART_Z = tuple(-2.15 - 0.51 * i for i in range(18))
HALF_WIDTH = dict(
    pods=1.58,
    grip_bulbs=1.54,
    receiver=1.06,
    receiver_top=0.60,
    stock_tube=0.74,
    stock_toe=0.82,
    brace=0.52,
    shroud=0.90,
    well=0.80,
    muzzle=0.76,
    grip=0.66,
    magazine=CLIP[2],
    bridge=0.49,
    rail=0.355,
)
ASSEMBLIES = dict(
    A="Muzzle",
    B="Shroud",
    C="Carry handle",
    D="Receiver",
    E="Grip and well",
    F="Stock",
    G="Clip",
    H="Hardware",
)
AIM_Z = 1.68
# Blueprint landmark and corresponding AP9 view position.
ANCHORS = {
    "tag_weapon": ((10.65, 0, -3.55), (0, 0, 2.078)),
    "trigger": ((12, 0, -3.55), (1.402, 0, 1.374)),
    "tag_clip": ((16, 0, -3.50), (4.952, 0, 1.602)),
    "tag_flash": ((29.5, 0, 0), (20.555, 0, 3.882)),
    "tag_bolt_animate": ((14.8, -0.79, 0), (1.962, -1.401, 4.921)),
    "rear_aim": ((9.35, 0, AIM_Z), (None, 0, 6.302)),
    "front_aim": ((26.10, 0, AIM_Z), (None, 0, 6.302)),
}
SCREWS = (
    (17.95, 1.72),
    (15.40, 2.282),
    (13.20, 2.282),
    (11, 2.282),
    (8.55, 1.78),
    (25.45, 0.28),
    (23.35, 0.40),
    (20.75, 0.42),
    (18.10, 0.42),
    (18.25, -2.25),
    (16.70, 0.88),
    (13.50, 0.90),
    (10.10, 0.90),
    (8.10, 0.62),
    (13.90, -2.35),
    (16.95, -3.20),
    (13.90, -3.95),
    (11.05, -4.45),
    (10.25, -6.15),
    (7.50, -5.25),
    (4.95, -3.95),
    (5.65, -0.25),
    (3.55, -0.35),
    (1.35, -3.65),
)
CAPTIVE = (0.05, 0, -1.55)
Y, O, C, R, T, S, P, W, B, F, H, K, G = (
    "mat_" + name
    for name in (
        "yellow_abs",
        "orange_abs",
        "charcoal_abs",
        "grip_rubber",
        "grip_orange",
        "silver_paint",
        "clear_pc",
        "spring_steel",
        "bolt_blue",
        "foam_blue",
        "hardware_steel",
        "decal_black",
        "shield_gold",
    )
)
# sRGB, metallic, roughness, F0, grain wavelength (mm), bump strength.
PALETTE = {
    Y: ("F5BD1E", 0, 0.40, 0.042, 0.15, 0.08),
    O: ("EC5B1C", 0, 0.25, 0.045, 0.15, 0.05),
    C: ("24252A", 0, 0.46, 0.040, 0.22, 0.14),
    R: ("31333E", 0, 0.72, 0.032, 0.35, 0.25),
    T: ("E05D19", 0, 0.72, 0.032, 0.35, 0.25),
    S: ("A8A6A2", 0.32, 0.38, 0.38, 0.11, 0.06),
    P: ("FAFCFF", 0, 0.015, 0.052, 0, 0),
    W: ("E8561A", 0.15, 0.28, 0.24, 0, 0),
    B: ("1E2A4E", 0, 0.42, 0.04, 0, 0),
    F: ("1D54C8", 0, 0.92, 0.018, 0.45, 0.35),
    H: ("7A7E85", 0.88, 0.28, 0.58, 0, 0),
    K: ("161719", 0, 0.48, 0.038, 0, 0),
    G: ("C4A838", 0, 0.48, 0.038, 0, 0),
}
REFERENCE = (
    Path.home()
    / ".t3/userdata/attachments/fcde61a1-fab3-4b9c-8800-5ec5cffbbe8a-68b23fdb-029c-41ac-af2e-bc2f7c3ad320.png"
)
CALIBRATION = {"left": (556.5, 50.0, 84.5), "right": (51.0, 557.0, 316.5)}
