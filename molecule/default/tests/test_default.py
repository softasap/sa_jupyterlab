import os

import testinfra.utils.ansible_runner

testinfra_hosts = testinfra.utils.ansible_runner.AnsibleRunner(
    os.environ['MOLECULE_INVENTORY_FILE']).get_hosts('all')


def test_hosts_file(host):
    f = host.file('/etc/hosts')

    assert f.exists
    assert f.user == 'root'
    assert f.group == 'root'


def test_jupyterlab_binary(host):
    jl = host.run('/opt/jupyterhub/bin/jupyter-lab --version')
    assert jl.rc == 0
    assert jl.stdout.strip()


def test_jupyterhub_binary(host):
    jh = host.run('/opt/jupyterhub/bin/jupyterhub --version')
    assert jh.rc == 0
    assert jh.stdout.strip()
