#import <Foundation/Foundation.h>

@interface LabPerson : NSObject
@property(nonatomic, copy) NSString *name;
@property(nonatomic) NSInteger age;
- (void)writeNameIvar:(NSString *)name;
@end

@implementation LabPerson
- (void)writeNameIvar:(NSString *)name { _name = [name copy]; }
- (BOOL)validateAge:(id *)value error:(NSError **)error {
    if (![*value isKindOfClass:NSNumber.class] || [*value integerValue] < 0 || [*value integerValue] > 150) {
        if (error) *error = [NSError errorWithDomain:@"KVCLab" code:1 userInfo:nil];
        return NO;
    }
    return YES;
}
@end

static void *NameObservationContext = &NameObservationContext;

@interface NameObserver : NSObject
@property(nonatomic, readonly) NSUInteger count;
- (instancetype)initWithPerson:(LabPerson *)person;
- (void)stop;
@end

@implementation NameObserver {
    LabPerson *_person;
    BOOL _observing;
    NSUInteger _count;
}
- (instancetype)initWithPerson:(LabPerson *)person {
    self = [super init];
    if (self) {
        _person = person;
        _observing = YES;
        [_person addObserver:self forKeyPath:@"name"
                     options:NSKeyValueObservingOptionInitial | NSKeyValueObservingOptionNew
                     context:NameObservationContext];
    }
    return self;
}
- (NSUInteger)count { return _count; }
- (void)observeValueForKeyPath:(NSString *)keyPath ofObject:(id)object
                       change:(NSDictionary<NSKeyValueChangeKey, id> *)change context:(void *)context {
    if (context != NameObservationContext) {
        [super observeValueForKeyPath:keyPath ofObject:object change:change context:context];
        return;
    }
    _count += 1;
}
- (void)stop {
    if (!_observing) return;
    _observing = NO;
    [_person removeObserver:self forKeyPath:@"name" context:NameObservationContext];
}
- (void)dealloc { [self stop]; }
@end

int main(void) {
    @autoreleasepool {
        LabPerson *person = [LabPerson new];
        [person setValue:@"first" forKey:@"name"];
        [person setValue:@21 forKey:@"age"];
        NSCAssert([[person valueForKey:@"age"] isEqual:@21], @"scalar boxing mismatch");
        puts("KVC scalar read/write: NSNumber <-> NSInteger=ok");

        BOOL undefinedCaught = NO;
        @try { [person valueForKey:@"notAProperty"]; }
        @catch (NSException *exception) {
            undefinedCaught = [exception.name isEqual:NSUndefinedKeyException];
        }
        NSCAssert(undefinedCaught, @"undefined key not rejected");
        puts("unknown KVC key=NSUndefinedKeyException");

        BOOL nilCaught = NO;
        @try { [person setValue:nil forKey:@"age"]; }
        @catch (NSException *exception) {
            nilCaught = [exception.name isEqual:NSInvalidArgumentException];
        }
        NSCAssert(nilCaught, @"nil scalar not rejected");
        puts("nil for scalar age=NSInvalidArgumentException");

        [person setValue:@(-1) forKey:@"age"];
        NSCAssert(person.age == -1, @"setter unexpectedly invoked KVC validation");
        id candidate = @(-1);
        NSError *error = nil;
        BOOL valid = [person validateValue:&candidate forKey:@"age" error:&error];
        NSCAssert(!valid && error != nil, @"invalid age was accepted");
        puts("setValue accepted -1; explicit validateValue rejected -1=ok");

        NameObserver *observer = [[NameObserver alloc] initWithPerson:person];
        NSCAssert(observer.count == 1, @"initial observation missing");
        [person setValue:@"second" forKey:@"name"];
        NSCAssert(observer.count == 2, @"setter change missing");
        puts("KVO initial + KVC setter change: callbacks=2");
        [person writeNameIvar:@"bypass"];
        NSCAssert([person.name isEqual:@"bypass"] && observer.count == 2, @"unexpected ivar notification");
        puts("direct ivar write changed name; callbacks still=2");
        [observer stop];
        [observer stop];
        person.name = @"after stop";
        NSCAssert(observer.count == 2, @"callback after stop");
        puts("stop twice + later setter: callbacks still=2");
    }
    return 0;
}
