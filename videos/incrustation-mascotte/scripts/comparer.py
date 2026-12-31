"""Vidéo de comparaison : à gauche la 3D simplement posée, à droite la 3D intégrée (lumière, ombres, flou, objets devant). usage : comparer.py <dossier rendu> <dossier yuv final> <sortie.mp4>"""
import os
import sys,subprocess; import compo; from compo import *; cv2.setNumThreads(2)
compo.plaque=lambda f,k=1: cv2.imread(S+f'room/f709/{f+1:04d}.jpg')[:,:,::-1].astype(np.float32)/255      # images extraites avec la bonne conversion de couleur
dos,yuv,out=sys.argv[1:4]; W,H=2160,3840
enc_=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1440x1280','-framerate','30','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','medium','-crf','18','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-map_metadata','-1','-movflags','+faststart',out],stdin=subprocess.PIPE)
def brut(f):       # la 3D telle quelle : pas d'ombre, pas d'accord d'exposition, pas d'objet devant
    p,r,a=deux(f,dos,brut=True); return (np.clip(enc(np.clip(r,0,1)),0,1)*255+.5).astype(np.uint8)[:,:,::-1]
def fini(f):
    b=np.fromfile(f'{yuv}/{f:04d}.yuv',np.uint8); s=subprocess.run(['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','yuv420p','-s',f'{W}x{H}','-color_range','tv','-colorspace','bt709','-i','-','-vf','scale=1080:1920:in_color_matrix=bt709:in_range=tv:out_range=pc:flags=area','-f','rawvideo','-pix_fmt','bgr24','-'],input=b.tobytes(),capture_output=True).stdout; return np.frombuffer(s,np.uint8).reshape(1920,1080,3)
if __name__=='__main__':
    deb,fin_=(int(sys.argv[4]),int(sys.argv[5])) if len(sys.argv)>5 else (0,286)
    # étiquettes en bas, hors de l'action
    from PIL import Image,ImageDraw,ImageFont; pol=os.environ.get('POLICE','DejaVuSans-Bold.ttf'); et=Image.new('L',(1440,1280),0); d=ImageDraw.Draw(et); ft=ImageFont.truetype(pol,30)
    for x,t in ((360,'3D simplement posée'),(1080,'3D intégrée')): d.text((x,1225),t,font=ft,fill=255,anchor='mm')
    et=np.asarray(et,np.float32)[...,None]/255; om=cv2.GaussianBlur(et[...,0],(0,0),5)[...,None]
    for f in range(deb,fin_):
        im=np.hstack([cv2.resize(x,(720,1280),interpolation=cv2.INTER_AREA) for x in (brut(f),fini(f))]).astype(np.float32); im[:,719:721]=255; im=im*(1-np.clip(om*1.6,0,.75)); im=im*(1-et)+245*et; enc_.stdin.write(np.clip(im+.5,0,255).astype(np.uint8).tobytes())
    enc_.stdin.close(); enc_.wait(); print('ok',out)
