using System;
using System.IO;
using System.Diagnostics;

public static class AvatarEdges {
    const int W=480, N=W*W;
    static readonly int[] queue=new int[N];
    static readonly byte[] background=new byte[N], contrast=new byte[N];
    static readonly int[] sums=new int[N], rows=new int[N];
    // Local averages reduce H.264 block noise without blurring the colour image.
    static void Box(byte[] channel,int radius) {
        for(int y=0;y<W;y++) {
            int offset=y*W, total=0;
            for(int x=-radius;x<=radius;x++) total+=channel[offset+Math.Max(0,x)];
            for(int x=0;x<W;x++) {
                rows[offset+x]=total;
                total+=channel[offset+Math.Min(W-1,x+radius+1)]-channel[offset+Math.Max(0,x-radius)];
            }
        }
        for(int x=0;x<W;x++) {
            int total=0;
            for(int y=-radius;y<=radius;y++) total+=rows[Math.Max(0,y)*W+x];
            for(int y=0;y<W;y++) {
                sums[y*W+x]=total;
                total+=rows[Math.Min(W-1,y+radius+1)*W+x]-rows[Math.Max(0,y-radius)*W+x];
            }
        }
    }

    static void Visit(int i, ref int end) {
        if (background[i]!=0 || sums[i]>7*25) return;
        background[i]=1;
        queue[end++]=i;
    }
    static void Expand(ref int end) {
        for(int j=0;j<end;j++) {
            int i=queue[j], x=i%W;
            if(x!=0) Visit(i-1,ref end);
            if(x!=W-1) Visit(i+1,ref end);
            if(i>=W) Visit(i-W,ref end);
            if(i<N-W) Visit(i+W,ref end);
        }
    }
    static double Ease(double v) {
        v=Math.Clamp(v,0.0,1.0);
        return v*v*(3-2*v);
    }
    static int Matte(byte[] rgb) {
        Array.Clear(background);
        for(int i=0,k=0;i<N;i++,k+=3)
            contrast[i]=(byte)Math.Min(24,255-Math.Min(rgb[k],Math.Min(rgb[k+1],rgb[k+2])));
        Box(contrast,2);
        int end=0;
        for(int x=0;x<W;x++) {
            Visit(x,ref end); Visit(N-W+x,ref end);
            Visit(x*W,ref end); Visit(x*W+W-1,ref end);
        }
        // Close-ups can put a sleeve across a corner and the torso along
        // the bottom. Keep the same white threshold and feathering, but
        // allow the subject to cover up to half the frame perimeter.
        int whiteCorners=background[0]+background[W-1]+background[N-W]+background[N-1];
        if(end<2*(W-1) || whiteCorners<2)
            throw new InvalidDataException("Clip lacks a consistent white surround");
        Expand(ref end);
        int outside=end;
        if(outside==N) throw new InvalidDataException("Empty avatar frame");
        // Feather the silhouette geometrically. The lightness of a garment
        // inside that silhouette has no effect on its opacity.
        Box(background,3);
        for(int i=0;i<N;i++) {
            if(sums[i]==0) continue;
            double alpha=1-Ease((sums[i]-5.0)/28.0);
            for(int k=i*3;k<i*3+3;k++) rgb[k]=(byte)Math.Round(rgb[k]*alpha);
        }
        return outside;
    }
    static Process Pipe(string exe,bool read,params string[] args) {
        var info=new ProcessStartInfo(exe) {UseShellExecute=false,CreateNoWindow=true,
            RedirectStandardOutput=read,RedirectStandardInput=!read};
        foreach(string arg in args) info.ArgumentList.Add(arg);
        return Process.Start(info);
    }
    public static void Convert(string exe,string source,string dest,int fps,bool encode=false,int maxKbps=0) {
        using var src=Pipe(exe,true,"-nostdin","-v","error","-threads","1","-max_pixels","2073600",
            "-protocol_whitelist","file","-f","mov","-i",source,"-t","10","-map","0:v:0","-filter_threads","1",
            "-vf","fps="+fps+",scale=480:480:force_original_aspect_ratio=decrease,pad=480:480:(ow-iw)/2:(oh-ih)/2:white",
            "-an","-pix_fmt","rgb24","-f","rawvideo","pipe:1");
        string[] inputArgs={"-nostdin","-v","error","-n","-f","rawvideo",
            "-pix_fmt","rgb24","-s","480x480","-r",fps.ToString(),"-i","pipe:0","-filter_threads","1"};
        string[] outputArgs=encode ? new[] {
            "-vf","scale=192:192,setsar=1","-c:v","libx264","-threads","1","-profile:v","baseline",
            "-level:v","2.0","-pix_fmt","yuv420p","-crf","18","-maxrate",maxKbps>0?maxKbps+"k":"400k","-bufsize",maxKbps>0?"32k":"400k",
            "-x264-params","aud=1:repeat-headers=1:ref=1:bframes=0:cabac=0:keyint=240:min-keyint=240:scenecut=0:open-gop=0",
            "-f","h264",dest
        } : new[] {"-c:v","ffv1","-pix_fmt","bgr0",dest};
        using var dst=Pipe(exe,false,System.Linq.Enumerable.ToArray(System.Linq.Enumerable.Concat(inputArgs,outputArgs)));
        using var deadline=new System.Threading.Timer(_=>{
            foreach(var process in new[]{src,dst}) try { if(!process.HasExited) process.Kill(); } catch(InvalidOperationException) {}
        },null,60000,-1);
        try {
            byte[] frame=new byte[N*3];
            int frames=0,min=N,max=0;
            Stream input=src.StandardOutput.BaseStream;
            while(input.ReadAtLeast(frame,frame.Length,false) is int n && n>0) {
                if(n!=frame.Length) throw new InvalidDataException("Short video frame");
                int count=Matte(frame);
                min=Math.Min(min,count);max=Math.Max(max,count);
                dst.StandardInput.BaseStream.Write(frame);
                frames++;
            }
            dst.StandardInput.Close();
            src.WaitForExit(); dst.WaitForExit();
            if(src.ExitCode!=0 || dst.ExitCode!=0 || frames==0)
                throw new InvalidDataException("Avatar transcoding failed");
            Console.WriteLine("Processed {0} frames at 480 px, outer background {1:P1} to {2:P1}",frames,(double)min/N,(double)max/N);
        } finally {
            if(!src.HasExited) src.Kill();
            if(!dst.HasExited) dst.Kill();
        }
    }
}
