# $1 = shot name -> anim/$1.mp4 at 30fps 1080x1920
ffmpeg -y -v error -framerate 8 -i /home/claude/s3d/anim/$1/%04d.jpg -vf "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,scale=1080:1920:flags=lanczos,unsharp=5:5:0.5:5:5:0,eq=contrast=1.05:saturation=1.08" -c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p /home/claude/s3d/anim/$1.mp4
