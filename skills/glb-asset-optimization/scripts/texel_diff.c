#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    int width;
    int height;
    unsigned char *pixels;
} Image;

typedef struct {
    uint64_t count[256];
    uint64_t squared;
    uint64_t total;
} Histogram;

static Image read_ppm(const char *path) {
    FILE *file = fopen(path, "rb");
    Image img = {0};
    int depth;
    if (!file || fscanf(file, "P6 %d %d %d", &img.width, &img.height, &depth) != 3 ||
        fgetc(file) != '\n' || depth != 255 || img.width < 1 || img.height < 1) {
        fprintf(stderr, "Invalid PPM: %s\n", path);
        exit(1);
    }
    size_t size = (size_t)img.width * img.height * 3;
    img.pixels = malloc(size);
    if (!img.pixels || fread(img.pixels, 1, size, file) != size) {
        fprintf(stderr, "Truncated PPM: %s\n", path);
        exit(1);
    }
    fclose(file);
    return img;
}

static void add(Histogram *hist, int error) {
    hist->count[error]++;
    hist->squared += error * error;
    hist->total++;
}

static unsigned percentile(const uint64_t *hist, unsigned n, uint64_t total, double fraction) {
    uint64_t target = (uint64_t)ceil(total*fraction);
    uint64_t sum = 0;
    for (unsigned i = 0; i < n; i++) {
        sum += hist[i];
        if (sum >= target) return i;
    }
    return n-1;
}

static void report(const Histogram *hist) {
    double rmse = sqrt((double)hist->squared/hist->total);
    printf("{\"rmse\":%.8f,\"psnr\":%.7f,\"p99\":%u,\"p999\":%u}",
           rmse, rmse > 0 ? 20 * log10(255 / rmse) : 999.0,
           percentile(hist->count,256,hist->total,.99),
           percentile(hist->count,256,hist->total,.999));
}

int main(int argc, char **argv) {
    if (argc != 4) return 1;
    Image src = read_ppm(argv[1]), dst = read_ppm(argv[2]);
    int want_normal = atoi(argv[3]);
    Histogram differences[4] = {0};
    uint64_t angle_hist[1801] = {0};
    uint64_t normal_count = 0;
    for (int y = 0; y < src.height; y++) {
        double py = fmax(0,fmin(dst.height-1,((y+.5)*dst.height/src.height)-.5));
        int y0 = (int)py, y1 = y0+1 < dst.height ? y0+1 : y0;
        double fy = py-y0;
        for (int x = 0; x < src.width; x++) {
            double px = fmax(0,fmin(dst.width-1,((x+.5)*dst.width/src.width)-.5));
            int x0 = (int)px, x1 = x0+1 < dst.width ? x0+1 : x0;
            double fx = px-x0, s[3], d[3];
            const unsigned char *at = src.pixels+((size_t)y*src.width+x)*3;
            const unsigned char *a = dst.pixels+((size_t)y0*dst.width+x0)*3;
            const unsigned char *b = dst.pixels+((size_t)y0*dst.width+x1)*3;
            const unsigned char *c = dst.pixels+((size_t)y1*dst.width+x0)*3;
            const unsigned char *e = dst.pixels+((size_t)y1*dst.width+x1)*3;
            for (int k = 0; k < 3; k++) {
                double lo = a[k]+fx*(b[k]-a[k]), hi = c[k]+fx*(e[k]-c[k]);
                double sampled = lo+fy*(hi-lo);
                int error = abs(at[k]-(int)lround(sampled));
                add(&differences[k],error);
                add(&differences[3],error);
                s[k] = 2*at[k]-255;
                d[k] = 2*sampled-255;
            }
            if (want_normal) {
                double ss = s[0]*s[0]+s[1]*s[1]+s[2]*s[2];
                double dd = d[0]*d[0]+d[1]*d[1]+d[2]*d[2];
                double cosine = dd > 1e-10 ? (s[0]*d[0]+s[1]*d[1]+s[2]*d[2])/sqrt(ss*dd) : -1;
                double angle = acos(fmin(1,fmax(-1,cosine)))*(1800.0/acos(-1.0));
                unsigned bucket = (unsigned)ceil(angle);
                angle_hist[bucket>1800?1800:bucket]++;
                normal_count++;
            }
        }
    }
    printf("{\"r\":"); report(&differences[0]);
    printf(",\"g\":"); report(&differences[1]);
    printf(",\"b\":"); report(&differences[2]);
    printf(",\"rgb\":"); report(&differences[3]);
    if (want_normal)
        printf(",\"normal\":{\"p99\":%.1f,\"p999\":%.1f}",
               percentile(angle_hist,1801,normal_count,.99)/10.0,
               percentile(angle_hist,1801,normal_count,.999)/10.0);
    puts("}");
    free(src.pixels);
    free(dst.pixels);
    return 0;
}
