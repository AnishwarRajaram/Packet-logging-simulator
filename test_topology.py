#!/usr/bin/python3

from mininet.net import Mininet
from mininet.node import OVSKernelSwitch, Controller
from mininet.nodelib import NAT
from mininet.cli import CLI
from mininet.log import setLogLevel, info

from mininet.node import Node

class LinuxRouter(Node):
    "A node with IP forwarding enabled."
    def config(self, **params):
        super(LinuxRouter, self).config(**params)
        self.cmd('sysctl net.ipv4.ip_forward=1') # Enable forwarding
        
def start_network():
    # Use Open vSwitch in Kernel mode for best performance on Ubuntu Server
    net = Mininet( controller=lambda name: Controller(name, port=6633),switch=OVSKernelSwitch)
    net.addController('c0') 
    
    r1 = net.addHost('r1', cls  = LinuxRouter, ip='10.0.0.3/8')
    s1 = net.addSwitch('s1', protocols='OpenFlow13')
    h1 = net.addHost('h1', ip='10.0.0.1/8', defaultRoute='via 10.0.0.3')
    h2 = net.addHost('h2', ip='10.0.0.2/8', defaultRoute='via 10.0.0.3')
    
    net.addLink(h1, s1)
    net.addLink(h2, s1)
    net.addLink(s1,r1)
    
    net.start()
    CLI(net)
    net.stop()
    
if __name__ == "__main__":
    setLogLevel('info')
    start_network()
    
        

