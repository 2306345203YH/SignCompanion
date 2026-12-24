package com.syfanyi.signcompanion;
import java.nio.*;
import java.nio.file.*;
class Orient {
    public static void main(String[] args) throws Exception {
        HandTracker.class.getMethod("submit",int[].class,int.class,int.class,int.class,
            boolean.class,boolean.class,boolean.class);
        var input=ByteBuffer.wrap(Files.readAllBytes(Path.of("captures.bin"))).order(ByteOrder.LITTLE_ENDIAN);
        var pixels=ByteBuffer.allocate(input.capacity()).order(ByteOrder.LITTLE_ENDIAN);
        while(input.remaining()!=0){
            int w=input.getInt(),h=input.getInt(),angle=input.getInt();
            boolean flip=input.get()!=0,left=input.get()!=0;
            input.position(input.position()+20);
            int[] src=new int[w*h],dst=new int[w*h];
            input.asIntBuffer().get(src);
            input.position(input.position()+src.length*4);
            HandTracker.orient(src,dst,w,h,angle,flip,left);
            pixels.asIntBuffer().put(dst);
            pixels.position(pixels.position()+dst.length*4);
        }
        Files.write(Path.of("java.bin"),java.util.Arrays.copyOf(pixels.array(),pixels.position()));
    }
}
