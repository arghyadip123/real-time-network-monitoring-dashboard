import tkinter as tk


def create_tk_icon(root):
    """Create a small in-memory Tk icon for the desktop window."""
    image = tk.PhotoImage(width=48, height=48, master=root)
    image.put("#0F172A", to=(0, 0, 48, 48))
    image.put("#111827", to=(4, 4, 44, 44))
    image.put("#38BDF8", to=(10, 22, 38, 26))
    image.put("#22C55E", to=(10, 10, 18, 18))
    image.put("#FACC15", to=(30, 10, 38, 18))
    image.put("#EF4444", to=(20, 30, 28, 38))
    image.put("#38BDF8", to=(15, 16, 17, 23))
    image.put("#38BDF8", to=(31, 16, 33, 23))
    image.put("#38BDF8", to=(23, 25, 25, 31))
    root.iconphoto(True, image)
    return image


def create_tray_icon_image():
    """Create a PIL tray image when optional tray dependencies exist."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None

    image = Image.new("RGB", (64, 64), "#0F172A")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((6, 6, 58, 58), radius=10, fill="#111827", outline="#38BDF8", width=3)
    draw.line((18, 32, 46, 32), fill="#38BDF8", width=4)
    draw.ellipse((14, 14, 28, 28), fill="#22C55E")
    draw.ellipse((36, 14, 50, 28), fill="#FACC15")
    draw.ellipse((25, 38, 39, 52), fill="#EF4444")
    draw.line((21, 27, 21, 32), fill="#38BDF8", width=3)
    draw.line((43, 27, 43, 32), fill="#38BDF8", width=3)
    draw.line((32, 32, 32, 38), fill="#38BDF8", width=3)
    return image
