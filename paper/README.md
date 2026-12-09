# Paper

[Read the final report](paper.pdf) by Xristopher Aliferis, University of Waterloo. The four-page main text is followed by the bibliography and the appendix. The PDF is the version submitted for CS 886 in December 2026.

## Build from source

Run the following from the repository root with Tectonic installed. The compiled copy is written to `build/paper/`.

```sh
mkdir -p build/paper
tectonic --outdir build/paper paper/paper.tex
```

Tectonic may need to download its TeX bundle on the first build. The manuscript uses [ACL's style files](https://github.com/acl-org/acl-style-files). The style, BibTeX style, bibliography, appendix source, and Figure 1 PDF are included here.

[Reproduce the figures and tables](../docs/paper-results.md)
