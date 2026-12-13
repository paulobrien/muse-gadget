using System.Buffers.Binary;

var builder = WebApplication.CreateBuilder(args);
builder.Logging.ClearProviders();
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 2 * 1024 * 1024);
var app = builder.Build();
var gate = new SemaphoreSlim(1,1); // One conversion uses the shared matte buffers.
app.MapGet("/health", () => Results.Ok());
app.MapPost("/encode/{key}", async (HttpRequest request, string key) => {
    if (key.Length != 64 || !key.All(char.IsAsciiHexDigit)) return Results.BadRequest();
    // Leave room for six 10-second streams, headers and frame checksums.
    // The original endpoint has no kind and retains its existing quality.
    int rate=0;
    if (request.Query.TryGetValue("kind",out var value)) {
        if (!int.TryParse(value.ToString(),out int kind) || kind is <0 or >5) return Results.BadRequest();
        rate=kind switch {0=>136,2=>112,_=>80};
    }
    if (!gate.Wait(0)) return Results.StatusCode(429);
    try {
        var tmp = Directory.CreateTempSubdirectory("clip-");
        try {
            var video = Path.Combine(tmp.FullName,"input.mp4");
            var h264 = Path.Combine(tmp.FullName,"idle.h264");
            await using (var file = File.Create(video))
                await request.Body.CopyToAsync(file,request.HttpContext.RequestAborted);
            AvatarEdges.Convert("/usr/bin/ffmpeg",video,h264,16,true,rate);
            byte[] pack=Pack(Convert.FromHexString(key),File.ReadAllBytes(h264));
            return Results.Bytes(pack,"application/octet-stream");
        } finally { tmp.Delete(true); }
    } catch (Exception) {
        return Results.StatusCode(422);
    } finally {gate.Release();}
});
app.Run();

static uint Crc(ReadOnlySpan<byte> bytes) {
    uint crc=0xffffffff;
    foreach(byte b in bytes) {
        crc^=b;
        for(int j=0;j<8;j++) crc=(crc>>1)^((crc&1)==1?0xedb88320u:0);
    }
    return ~crc;
}

// MAVPK01, one looping idle clip. All integers in the SDK format are little-endian.
static byte[] Pack(byte[] key,byte[] video) {
    var offsets=new List<int>();
    for(int i=0;i+4<video.Length;i++) {
        if(video[i]==0 && video[i+1]==0 && video[i+2]==0 && video[i+3]==1 &&
           video[i+4]==9) offsets.Add(i);
    }
    if(offsets.Count is <1 or >160 || offsets[0]!=0) throw new InvalidDataException();
    int frames=offsets.Count;
    offsets.Add(video.Length);
    byte[] data=new byte[80+frames*8+video.Length];
    if(data.Length>1048576) throw new InvalidDataException();
    void U32(int offset,uint n) => BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(offset),n);
    void U16(int offset,ushort n) => BinaryPrimitives.WriteUInt16LittleEndian(data.AsSpan(offset),n);
    "MAVPK01\0"u8.CopyTo(data);
    U32(8,(uint)data.Length);
    U16(12,192); U16(14,192); U16(16,16); U16(18,1); U32(20,1);
    key.CopyTo(data,28);
    U16(64,0); U16(66,1); U32(68,(uint)frames); U32(72,(uint)data.Length-80);
    int pos=80;
    for(int i=0;i<frames;i++) {
        var unit=video.AsSpan(offsets[i],offsets[i+1]-offsets[i]);
        if(unit.Length is <6 or >32768) throw new InvalidDataException();
        U32(pos,(uint)unit.Length); U32(pos+4,Crc(unit));
        unit.CopyTo(data.AsSpan(pos+8));
        pos+=8+unit.Length;
    }
    U32(76,Crc(data.AsSpan(80)));
    U32(24,Crc(data.AsSpan(64)));
    U32(60,Crc(data.AsSpan(0,60)));
    return data;
}
