# sa_jupyterlab

Ansible role provisioning a multi-user **JupyterLab** environment:
a **JupyterHub** install (venv or conda python) serving the JupyterLab UI
(`default_url = /lab`) through `configurable-http-proxy`, spawning
single-user servers via **sudospawner**, with systemd (and OpenRC on
Alpine) service units.

## Role defaults and behaviour

| Variable | Default | Notes |
|---|---|---|
| `jupyterhub_python` | `virtualenv` | python runtime selector: `virtualenv` \| `default` \| `python3` → venv at `/opt/jupyterhub`; `anaconda` → the conda install owns the stack |
| `jupyterlab_version` | `4.7.0` | **pinned** jupyterlab release (live-verified 2026-12-31; legacy role installed an unpinned 2018-era 0.x/1.x). Needs python ≥ 3.11 — on the RedHat family (rocky9 default python is 3.9) the venv is built on AppStream `python3.11` |
| `jupyterhub_users` | `["ubuntu"]` | system users to add to the `jupyter` group (users missing on the host are skipped) |
| `option_install_git` | `True` | distro git (legacy `ppa:git-core/ppa` machinery dropped) |
| `option_install_python3` | `True` | distro python3 + venv prerequisites (legacy source-build path dropped) |
| `option_install_anaconda` | `False` | opt-in anaconda install (~1GB, glibc-only — unsupported on Alpine). Required for `jupyterhub_python: "anaconda"` |
| `option_install_nodejs` | `True` | distro nodejs — needed only for the hub's `configurable-http-proxy` (pinned 4.6.3, last CommonJS line: 5.x is ESM-only and refuses to exec on distro node 16/18) |
| `option_upgrade_pip_in_jupyter_venv` | `False` | upgrade pip inside the venv before installing the stack |
| `jupyterhub_properties` | (see defaults) | lineinfile patches applied to `/etc/jupyterlab/jupyterhub_config.py` — sudospawner spawner class, cookie secret, sqlite db path, `default_url = /lab`, `allow_all` authenticator |
| `jupyterhub_cookie_secret` | demo hex | demo-grade default; rotate for anything exposed beyond localhost |

Version policy: `jupyterlab` is version-pinned (the GOLD gate asserts
`jupyterlab --version` equals the pin); `jupyterhub`, `sudospawner` and
`jupyterhub-systemdspawner` track pip latest; `git` and `nodejs` are
distro-tracked (observed spread: nodejs 16.x rocky9, 18.x alpine319 +
ubuntu2404, 20.x debian13).

Services: `jupyterlab.service` (systemd) or `/etc/init.d/jupyterlab`
(OpenRC, Alpine) runs `jupyterhub -f /etc/jupyterlab/jupyterhub_config.py`
as user `jupyter`, logging via journald (systemd) or
`/var/log/jupyterlab/` (OpenRC).

## Usage (example)

```YAML
- {
    role: "sa_jupyterlab",
    jupyterhub_python: "virtualenv",
    jupyterlab_version: "4.7.0",
    jupyterhub_users: ["ubuntu"],
  }
```

or via galaxy:

```YAML
     - {
         role: "softasap.sa_jupyterlab"
       }
```

## Validating sudospawner configured correctly

https://jupyterhub.readthedocs.io/en/stable/howto/configuration/config-sudo.html

### test sudo setup
Passes
```sh
sudo -u ubuntu sudo -n -u $USER /opt/jupyterhub/bin/sudospawner --help
```

```sh
sudo -u ubuntu sudo -n -u $USER echo 'fail'
sudo: a password is required
```

## Test that PAM works

```shell
 sudo -u ubuntu /opt/jupyterhub/bin/python3 -c "import pamela, getpass; print(pamela.authenticate('$USER', getpass.getpass()))"
Password:
None
```

wrong password leads to 

`pamela.PAMError: [PAM Error 7] Authentication failure`

## Migration notes (2026 boilerplate port)

Drops are deliberate and documented (nothing eliminated silently):

- **Python runtime selector kept, paths made honest.**
  `jupyterhub_python: virtualenv/default/python3` all resolve to the venv
  on the distro python3 (AppStream python3.11 on RedHat). The legacy
  **source-built python3** path (python.org tarball compiled into
  /usr/local, EOL point releases, `option_install_epel` machinery) is
  dropped — the sa-python source-build sunset precedent. The legacy
  `python_major_version` / `python_version` / `nodejs_version` variables
  went with it.
- **Anaconda path is opt-in now** (`option_install_anaconda: False`,
  was `True`): ~1GB installer, glibc-only (no Alpine/musl). Refreshed to
  the current distribution (2024.10-1 → 2026.07-1) with the conda ≥ 25
  channel-ToS acceptance. The legacy `conda install setuptools` shim is
  gone (modern distributions ship setuptools).
- **rustup triple-install dropped** (was `curl | sh` for the jupyter user,
  the invoking user and root): jupyterlab 4.x / jupyterhub ship as wheels —
  no rust toolchain needed.
- **NodeSource node repo machinery dropped** (apt_key + `node_<major>.x`
  repos + version pins + global npm build tools + the
  `cap_net_bind_service` capability on /usr/bin/node): node is needed only
  to run `configurable-http-proxy` (distro-tracked; the proxy itself is
  pinned 4.6.3 — see table above).
- **Legacy systemd template fix**: the
  `Environment="JPY_COOKIE_SECRET=\"$(openssl rand -hex 1024)\""` line was
  dropped — systemd `Environment=` performs no command substitution (the
  literal string leaked) and the cookie secret is set in the hub config.
- **Travis/Pipfile-era scaffolding replaced**: `.travis.yml`,
  `.pre-commit-config.yaml`, `Pipfile`, `molecule/requirements-dev.txt`,
  `molecule/update_deps.sh`, travis-era `tests/Dockerfile.*`,
  `tests/setup*`, `tests/inventory`, `tests/initctl_faker`,
  `molecule/Readme.md`, `molecule/default/playbook_vars.yml`,
  `molecule/default/ansible.cfg`, `molecule/default/yaml-lint.yml` →
  Poetry env + GitHub Actions CI + libvirt molecule scenarios.
- **box-example modernized**: env-driven plain `ansible-playbook`
  provisioner (`provision_box.sh`, connection via `REMOTE_HOST` /
  `BOX_USER` / `BOX_DEPLOY_PASS` env vars), Python 3 bootstraps, galaxy
  dependency init (`init_galaxy.sh` + `requirements.yml`); the dead
  `.projmodules`/`init.sh` submodule flow, the Python 2 bootstrap and the
  vendored `box-example/roles` clone are gone.
- **`option_install_python2` knob dropped** — dead in the legacy role
  (declared in defaults, never read by any task; Python 2 is EOL since
  2020). Python runtime selection is `jupyterhub_python` (virtualenv /
  default / python3), as described above.

## Testing

```sh
make molecule-libvirt          # full cycle on ubuntu2404/debian13/rocky9/alpine319 (KVM)
make molecule-libvirt-converge # converge-only iteration gate
make molecule-docker           # geerlingguy ubuntu2404+ubuntu2604 containers
```

Molecule runs through the repo's Poetry environment (`poetry install`
first; molecule 25.1.0, ansible 11.x). The docker scenario uses the
safe systemd-in-container recipe (private cgroup namespace, no host
cgroup bind).

Copyright and license
---------------------

Code is dual licensed under the [BSD 3 clause] (https://opensource.org/licenses/BSD-3-Clause) and the [MIT License] (http://opensource.org/licenses/MIT). Choose the one that suits you best.

Reach us:

Subscribe for roles updates at [FB] (https://www.facebook.com/SoftAsap/)

Join gitter discussion channel at [Gitter](https://gitter.im/softasap)

Discover other roles at  http://www.softasap.com/roles/registry_generated.html

visit our blog at http://www.softasap.com/blog/archive.html
