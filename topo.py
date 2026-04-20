#!/usr/bin/python3

from mininet.net import Mininet
from mininet.node import RemoteController, OVSSwitch
from mininet.nodelib import NAT
from mininet.cli import CLI
from mininet.log import setLogLevel, info

def initialize_network(net):
    info("*** Priming Network: Pre-learning MAC addresses\n")
    for host in net.hosts:
        # Each host pings a non-existent IP to broadcast its presence (Gratuitous ARP)
        # Or better: use arping to the gateway
        host.cmd('arping -c 1 -A 10.0.0.254 &') 
    info("*** Discovery complete. Switch tables are now populated.\n")
    
    
def start_network():
    # Use Open vSwitch in Kernel mode for best performance on Ubuntu Server
    net = Mininet(controller=RemoteController,switch=OVSSwitch, waitConnected = True)

    info("*** Adding Remote Controller (os-ken)\n")
    # os-ken usually listens on 6633 or 6653
    net.addController('c0', ip='127.0.0.1', port=6633)
   

    info("*** Adding Hosts in Star Topology\n")
    # Setting defaultRoute to the NAT gateway (10.0.0.254)
    
    
    h1 = net.addHost('h1', ip='10.0.0.1/24', defaultRoute='via 10.0.0.254')
    h2 = net.addHost('h2', ip='10.0.0.2/24', defaultRoute='via 10.0.0.254')

    info("*** Adding OpenFlow 1.3 Switch\n")
    s1 = net.addSwitch('s1', protocols='OpenFlow13')
    

    info("*** Adding NAT Gateway for Internet Access\n")
    # This bridges your virtual 10.0.0.x network to your Ubuntu Server's real IP
    # The 'inet' parameter might need to match your actual interface (e.g., eth0 or ens3)
    net.addNAT('nat0', connect=s1, ip='10.0.0.254').configDefault()
    
    
    info("*** Creating Star Links\n")
    net.addLink(h1, s1)
    net.addLink(h2, s1)
    

    info("*** Starting Network\n")
    net.start()
    
    initialize_network(net)

    info("*** Running CLI\n")
    CLI(net)

    info("*** Stopping Network\n")
    net.stop()

if __name__ == '__main__':
    setLogLevel('info')
    start_network()
