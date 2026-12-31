// Draws the icon: the window's flask with its two fangs, black paper, bone outline, red ink.
// The shape and the uneven edge are those of window/flask.blood and window/ink.blood. Run scripts/icon.sh.
#import <AppKit/AppKit.h>
#include <math.h>
#include <stdint.h>

#define POINTS 2048
typedef struct { NSPoint p[POINTS]; int n; } Shape;

static void add(Shape *s, double x, double y) { if (s->n < POINTS) s->p[s->n++] = NSMakePoint(x, y); }

static void bend(Shape *s, double ax, double ay, double bx, double by, double cx, double cy, double dx, double dy) {
    for (int i = 0; i < 25; i++) {
        double t = i / 24.0, u = 1 - t, p = u * u * u, q = 3 * u * u * t, r = 3 * u * t * t, w = t * t * t;
        add(s, p * ax + q * bx + r * cx + w * dx, p * ay + q * by + r * cy + w * dy);
    }
}

static double hash(uint64_t n, uint64_t seed) {
    uint64_t x = n * 2654435 + seed * 40503 + 12345;
    x = (x ^ (x >> 13)) % 1000003;
    x = (x * 48271) % 2147483647;
    return (double)(x % 2001) / 1000.0 - 1.0;
}

static double stray(double at, uint64_t seed) {
    uint64_t n = (uint64_t)(at / 7.0);
    double t = at / 7.0 - (double)n;
    double wave = hash(n, seed) * (1 - t) + hash(n + 1, seed) * t;
    return hash((uint64_t)(at / 3.0), seed + 7) > 0.86 ? wave * 0.5 - 0.5 : wave * 0.5;
}

// A closed outline, clockwise as seen with y down, `out` further out and with an edge that strays up to `rough`.
static Shape inked(const Shape *o, double rough, double out, uint64_t seed) {
    Shape d = { .n = 0 };
    double walked = 0;
    for (int i = 0; i < o->n; i++) {
        NSPoint a = o->p[i], b = o->p[(i + 1) % o->n];
        double dx = b.x - a.x, dy = b.y - a.y, len = sqrt(dx * dx + dy * dy);
        if (len <= 0) continue;
        int steps = (int)fmax(1, len / 1.5);
        for (int k = 0; k < steps; k++) {
            double t = (double)k / steps, m = (stray(walked + len * t, seed) * rough + out) / len;
            add(&d, a.x + dx * t + dy * m, a.y + dy * t - dx * m);
        }
        walked += len;
    }
    return d;
}

static NSBezierPath *path(const Shape *s) {
    NSBezierPath *p = [NSBezierPath bezierPath];
    [p moveToPoint:s->p[0]];
    for (int i = 1; i < s->n; i++) [p lineToPoint:s->p[i]];
    [p closePath];
    return p;
}

static NSColor *rgb(int hex) {
    return [NSColor colorWithSRGBRed:(hex >> 16) / 255.0 green:(hex >> 8 & 255) / 255.0 blue:(hex & 255) / 255.0 alpha:1];
}

// At 16 pixels nothing drawn survives: every pixel is set here by hand, one letter each.
// k black paper, w bone, r red ink, d the empty glass.
static const char *const TINY[16] = {
    "..kkkkkkkkkkkk..",
    ".kkkkwwwwwwkkkk.",
    "kkkkkkwddwkkkkkk",
    "kkkkkkwddwkkkkkk",
    "kkkkkwddddwkkkkk",
    "kkkkwddddddwkkkk",
    "kkkwddddddddwkkk",
    "kkwrrrrrrrrrrwkk",
    "kkwrrwwrrwwrrwkk",
    "kkwrrwwrrwwrrwkk",
    "kkwrrrwrrwrrrwkk",
    "kkwrrrrrrrrrrwkk",
    "kkkwrrrrrrrrwkkk",
    "kkkkwwwwwwwwkkkk",
    ".kkkkkkkkkkkkkk.",
    "..kkkkkkkkkkkk..",
};

static void draw_tiny(void) {
    for (int y = 0; y < 16; y++) for (int x = 0; x < 16; x++) {
        char c = TINY[y][x];
        if (c == '.') continue;
        [rgb(c == 'w' ? 0xF2F2F2 : c == 'r' ? 0xDC1F3A : c == 'd' ? 0x161616 : 0x0A0A0A) setFill];
        NSRectFill(NSMakeRect(x * 64, (15 - y) * 64, 64, 64));
    }
}

// Below 64 pixels the lines are heavier, the edge calmer and the fangs bigger, or they're lost.
typedef struct { double height, glass, rough, neck, level; } Cut;

static const Cut LARGE = { 600, 4.6, 1.6, 0, 0.56 };
static const Cut MEDIUM = { 690, 7.6, 0.8, 2, 0.60 };

// In the flask's own points.
static const NSPoint FANGS[2][3] = { { {55, 140}, {71, 141}, {62, 176} }, { {79, 141}, {95, 140}, {88, 176} } };
// In the 32 pixels of the small icon, y down: on the grid, so that their edges stay sharp.
static const NSPoint FANGS32[2][3] = { { {11, 19}, {15, 19}, {14, 25} }, { {17, 19}, {21, 19}, {18, 25} } };

static void draw(int px) {
    if (px == 16) { draw_tiny(); return; }
    BOOL small = px <= 32;
    const Cut *c = small ? &MEDIUM : &LARGE;
    // macOS's grid: a rounded square of 824 in 1024. The small size uses more of it, or nothing is left.
    double edge = small ? 40 : 100;
    [rgb(0x0A0A0A) setFill];
    [[NSBezierPath bezierPathWithRoundedRect:NSMakeRect(edge, edge, 1024 - 2 * edge, 1024 - 2 * edge)
                                     xRadius:(1024 - 2 * edge) * 0.225 yRadius:(1024 - 2 * edge) * 0.225] fill];

    // From the flask's own points (150 by 210, y down) to the middle of the icon.
    double scale = c->height / 182.0;
    [NSGraphicsContext saveGraphicsState];
    NSAffineTransform *t = [NSAffineTransform transform];
    [t translateXBy:512 - 75 * scale yBy:512 + 105 * scale];
    [t scaleXBy:scale yBy:-scale];
    [t concat];

    double n = c->neck, top = 14;
    Shape flask = { .n = 0 };
    add(&flask, 57 - n, top);
    add(&flask, 93 + n, top);
    bend(&flask, 93 + n, 60, 93 + n, 72, 134, 92, 134, 136);
    bend(&flask, 134, 136, 134, 174, 107, 196, 75, 196);
    bend(&flask, 75, 196, 43, 196, 16, 174, 16, 136);
    bend(&flask, 16, 136, 16, 92, 57 - n, 72, 57 - n, 60);

    Shape outer = inked(&flask, c->rough, c->glass, 5), inner = inked(&flask, c->rough * 0.6, -c->glass, 9);
    [rgb(0xF2F2F2) setFill];
    [path(&outer) fill];
    [rgb(0x161616) setFill];
    [path(&inner) fill];

    [NSGraphicsContext saveGraphicsState];
    [path(&inner) addClip];
    double y = 196 - (196 - 14 - 34) * c->level;
    Shape ink = { .n = 0 };
    for (int x = 0; x <= 150; x += 2) add(&ink, x, y + (small ? 0 : 3.4 * sin(x / 11.0) + 1.6 * sin(x / 5.0 + 1)));
    add(&ink, 150, 210);
    add(&ink, 0, 210);
    [rgb(0xDC1F3A) setFill];
    [path(&ink) fill];
    [NSGraphicsContext restoreGraphicsState];

    // The stopper's lip.
    Shape lip = { .n = 0 };
    double lx = 49 - n * 1.5, lw = 52 + n * 3, lh = small ? 12 : 9;
    add(&lip, lx, 12 - lh / 2); add(&lip, lx + lw, 12 - lh / 2); add(&lip, lx + lw, 12 + lh / 2); add(&lip, lx, 12 + lh / 2);
    Shape lipped = inked(&lip, c->rough, c->glass - 3, 3);
    [rgb(0xF2F2F2) setFill];
    [path(&lipped) fill];

    if (small) [NSGraphicsContext restoreGraphicsState];
    [rgb(0xF2F2F2) setFill];
    for (int f = 0; f < 2; f++) {
        Shape fang = { .n = 0 };
        for (int i = 0; i < 3; i++) {
            if (small) add(&fang, FANGS32[f][i].x * 32, (32 - FANGS32[f][i].y) * 32);
            else add(&fang, FANGS[f][i].x, FANGS[f][i].y);
        }
        [path(&fang) fill];
    }
    if (!small) [NSGraphicsContext restoreGraphicsState];
}

int main(int argc, char **argv) {
    @autoreleasepool {
        if (argc < 2) return 2;
        for (NSNumber *size in @[ @16, @32, @64, @128, @256, @512, @1024 ]) {
            int px = size.intValue;
            NSBitmapImageRep *rep = [[NSBitmapImageRep alloc] initWithBitmapDataPlanes:NULL pixelsWide:px pixelsHigh:px
                bitsPerSample:8 samplesPerPixel:4 hasAlpha:YES isPlanar:NO colorSpaceName:NSCalibratedRGBColorSpace
                bytesPerRow:0 bitsPerPixel:0];
            rep = [rep bitmapImageRepByRetaggingWithColorSpace:NSColorSpace.sRGBColorSpace];
            [NSGraphicsContext saveGraphicsState];
            NSGraphicsContext.currentContext = [NSGraphicsContext graphicsContextWithBitmapImageRep:rep];
            NSAffineTransform *t = [NSAffineTransform transform];
            [t scaleBy:px / 1024.0];
            [t concat];
            draw(px);
            [NSGraphicsContext restoreGraphicsState];
            NSData *png = [rep representationUsingType:NSBitmapImageFileTypePNG properties:@{}];
            NSString *dir = @(argv[1]);
            if (px != 64 && px <= 512) [png writeToFile:[dir stringByAppendingFormat:@"/icon_%dx%d.png", px, px] atomically:YES];
            if (px >= 32 && px != 128) [png writeToFile:[dir stringByAppendingFormat:@"/icon_%dx%d@2x.png", px / 2, px / 2] atomically:YES];
        }
    }
    return 0;
}
