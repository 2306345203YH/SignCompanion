"""Compile the unmodified Android HandTracker.java against isolated desktop doubles."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
JDK = Path("C:/Program Files/Unity/Hub/Editor/6000.5.5f1/Editor/Data/PlaybackEngines/AndroidPlayer/OpenJDK/bin")
API = "com.google.mediapipe."
VISION = API + "tasks.vision."
IMAGE = API + "framework.image."
CHECK = "import com.syfanyi.signcompanion.LifecycleCheck;"


def stub(full_name, body, imports="", extra=""):
    package, name = full_name.rsplit(".", 1)
    source = f"package {package}; {imports} public class {name} {extra} {{ {body} }}"
    (path / f"{name}.java").write_text(source, encoding="utf8")


with TemporaryDirectory() as tmp:
    path = Path(tmp)
    stub("android.content.Context", "")
    stub("android.app.Activity", "public android.content.Context getApplicationContext() { return this; }",
         extra="extends android.content.Context")
    stub("android.os.SystemClock", "public static long uptimeMillis() { return 0; }")
    stub(IMAGE + "MPImage", "public static final int IMAGE_FORMAT_RGBA=1; public void close() {}",
         extra="implements AutoCloseable")
    stub(IMAGE + "ByteBufferImageBuilder", """
        public ByteBufferImageBuilder(java.nio.ByteBuffer b, int w, int h, int fmt) {}
        public MPImage build() {return new MPImage();}""")
    stub(API + "tasks.core.BaseOptions", """
        public static BaseOptions builder(){return new BaseOptions();}
        public BaseOptions setModelAssetPath(String path){return this;}
        public BaseOptions build(){return this;}""")
    stub(VISION + "core.RunningMode", "public static final int IMAGE=1, VIDEO=2;")
    # The 1x1 frame skips hand inference, leaving real pose packing and executor logic intact.
    for prefix in ("Hand", "Pose"):
        name = prefix + "Landmarker"
        package = VISION + name.lower() + "."
        opts = name + "Options"
        setup = "".join(f"public {opts} set{k}(Object v){{return this;}}" for k in (
            "BaseOptions", "RunningMode", "NumHands", "NumPoses", "MinHandDetectionConfidence", "MinHandPresenceConfidence"))
        stub(package + name, f"""
            public static class {opts} {{
                public static {opts} builder(){{return new {opts}();}}
                {setup} public {opts} build(){{return this;}}
            }}
            public static {name} createFromOptions(android.content.Context c,{opts} opts){{return new {name}();}}
            """ + ("""
            public HandLandmarker(){LifecycleCheck.event("hands");}
            public HandLandmarkerResult detect(Object image){throw new AssertionError();}
            public void close(){LifecycleCheck.event("release");}
            """ if prefix == "Hand" else """
            int id = LifecycleCheck.create();
            public PoseLandmarkerResult detectForVideo(Object image, long ts) {
                LifecycleCheck.detect(id); return new PoseLandmarkerResult(id);
            }
            public void close(){LifecycleCheck.event("close"+id);}
            """), CHECK)
        stub(package + name + "Result", f"""
            public record Point(float x,float y,float z,Optional<Float> visibility) {{}}
            public record Side(String categoryName, float score) {{}}
            public List<List<Side>> handedness(){{return List.of();}}
            int id;
            public {name}Result(int id){{this.id=id;}}
            public List<List<Point>> landmarks(){{return List.of(Collections.nCopies(33,new Point(id,0,0,Optional.of(1f))));}}
            """, "import java.util.*;")
    run([JDK / "javac", "-d", path, ROOT / "unity/Assets/Plugins/Android/HandTracker.java",
         HERE / "LifecycleCheck.java", *path.glob("*.java")], check=True, timeout=45)
    run([JDK / "java", "-cp", path, "com.syfanyi.signcompanion.LifecycleCheck"], check=True, timeout=20)
