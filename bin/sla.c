/*
 * sla.c — compiled wrapper for slurm-analyzer
 *
 * Build:
 *   make -C bin/
 *   # or override the project dir at compile time:
 *   gcc -O2 -DSLA_PROJECT_DIR='"/custom/path"' -o bin/sla bin/sla.c
 *
 * Install:
 *   make -C bin/ install
 *   # installs to ~/.local/bin/sla
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#ifndef SLA_PROJECT_DIR
#define SLA_PROJECT_DIR "/home/axa230262/programs/slurm-analyzer"
#endif

/* Try to locate uv in common places.
   Returns the first path that is executable, or NULL. */
static const char *find_uv(void) {
    static const char *candidates[] = {
        /* Let PATH resolve it first */
        "uv",
        NULL,
    };
    /* execlp / execvp searches PATH for bare names; just return "uv" and
       let execvp do the search. If uv is not on PATH, execvp will fail and
       we'll print a helpful message. */
    (void)candidates;
    return "uv";
}

int main(int argc, char *argv[]) {
    const char *uv = find_uv();

    /*
     * Build: ["uv", "run", "--directory", SLA_PROJECT_DIR, "sla", <argv[1:]...>, NULL]
     * Fixed prefix is 5 elements; we append argc-1 user args, plus the NULL sentinel.
     */
    int prefix = 5;
    int total  = prefix + (argc - 1) + 1;  /* +1 for NULL */

    char **args = (char **)malloc((size_t)total * sizeof(char *));
    if (!args) {
        perror("malloc");
        return 1;
    }

    args[0] = (char *)uv;
    args[1] = (char *)"run";
    args[2] = (char *)"--directory";
    args[3] = (char *)SLA_PROJECT_DIR;
    args[4] = (char *)"sla";

    for (int i = 1; i < argc; i++) {
        args[prefix + i - 1] = argv[i];
    }
    args[total - 1] = NULL;

    execvp(uv, args);

    /* execvp only returns on failure */
    fprintf(stderr, "sla: failed to exec '%s': ", uv);
    perror(NULL);
    fprintf(stderr,
            "Make sure 'uv' is installed and on your PATH.\n"
            "  Install: curl -LsSf https://astral.sh/uv/install.sh | sh\n"
            "Project dir: %s\n", SLA_PROJECT_DIR);

    free(args);
    return 1;
}
