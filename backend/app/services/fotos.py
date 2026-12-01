"""Small private previews; preserve original uploads for downloads."""
from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError

def miniatura(data):
 try:
  with Image.open(BytesIO(data)) as source:
   if source.width*source.height>30_000_000:return None
   image=ImageOps.exif_transpose(source)
   image.thumbnail((256,256),Image.Resampling.LANCZOS)
   if image.mode!='RGB':
    rgba=image.convert('RGBA');image=Image.new('RGB',rgba.size,'white');image.paste(rgba,mask=rgba.getchannel('A'))
   output=BytesIO();image.save(output,format='JPEG',quality=75,optimize=True)
   return output.getvalue()
 except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError):return None
