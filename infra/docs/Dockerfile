# The documentation site as an image: the static output of `mkdocs build` behind nginx.
# Built by `task docs:image` (the site is rendered first, into .site/).
FROM nginxinc/nginx-unprivileged:1.29-alpine
COPY .site /usr/share/nginx/html
