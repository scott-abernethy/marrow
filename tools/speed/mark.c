// mark NAME ...   Tells the probe that everything before it has finished. Extra arguments are ignored.
#include <stdio.h>
int main(int n, char **a) {
    if (n > 1) printf("\033]7777;%s\a", a[1]);
    return 0;
}
