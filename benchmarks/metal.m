#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
int main(){@autoreleasepool{id<MTLDevice>d=MTLCreateSystemDefaultDevice(); NSLog(@"%@ devices %lu",d.name,(unsigned long)MTLCopyAllDevices().count);if(!d)return 1;id<MTLCommandQueue>q=[d newCommandQueue];id<MTLCommandBuffer>b=[q commandBuffer];[b commit];[b waitUntilCompleted];NSLog(@"status %lu",(unsigned long)b.status);return b.status==MTLCommandBufferStatusCompleted?0:2;}}
