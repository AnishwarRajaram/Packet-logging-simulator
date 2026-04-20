from os_ken.base import app_manager
from os_ken.controller import ofp_event
from os_ken.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from os_ken.ofproto import ofproto_v1_3
from os_ken.lib.packet import packet, ethernet, ipv4
import sys
import signal

# Using OSKenApp as identified in your dir() results
class PacketLogger(app_manager.OSKenApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(PacketLogger, self).__init__(*args, **kwargs)
        self.mac_to_port = {}
        signal.signal(signal.SIGINT, self._handle_sigint)
        
    def _handle_sigint(self, signum, frame):
        """Custom handler for SIGINT"""
        print("\n[!] SIGINT received. Initiating graceful shutdown...")
        self.close()
        # Exit the process manually after cleanup
        sys.exit(0)

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        
        # Table-miss flow entry
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER,
                                          ofproto.OFPCML_NO_BUFFER)]
        self.add_flow(datapath, 0, match, actions)

    def add_flow(self, datapath, priority, match, actions):
        parser = datapath.ofproto_parser
        inst = [parser.OFPInstructionActions(datapath.ofproto.OFPIT_APPLY_ACTIONS,
                                             actions)]
        mod = parser.OFPFlowMod(datapath=datapath, priority=priority,
                                match=match, instructions=inst)
        datapath.send_msg(mod)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def _packet_in_handler(self, ev):
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match['in_port']

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]
        
        # IGNORE IPv6 and LLDP to stop "Ghost" duplicates
        if eth.ethertype in [0x86dd, 0x88cc]:
            return

        dst, src = eth.dst, eth.src
        dpid = datapath.id
        self.mac_to_port.setdefault(dpid, {})

        # 1. Update Python MAC Table
        self.mac_to_port[dpid][src] = in_port

        # 2. Log ONLY on the initial Packet-In
        ip_pkt = pkt.get_protocol(ipv4.ipv4)
        if ip_pkt:
            print(f" [LOG] {ip_pkt.src} -> {ip_pkt.dst} | Port: {in_port}")

        # 3. Decision Logic
        out_port = self.mac_to_port[dpid].get(dst, ofproto.OFPP_FLOOD)
        
        # SILENT actions for the immediate PacketOut
        out_actions = [parser.OFPActionOutput(out_port)]

        # 4. Install Flow ONLY if we aren't flooding
        if out_port != ofproto.OFPP_FLOOD:
            # Hardened Match
            match = parser.OFPMatch(in_port=in_port, eth_src=src, eth_dst=dst)
            
            # DOUBLE ACTION for the hardware table
            flow_actions = [parser.OFPActionOutput(out_port), 
                            parser.OFPActionOutput(ofproto.OFPP_CONTROLLER, 128)]
            
            # If the switch buffered the packet, we let the FlowMod handle it
            if msg.buffer_id != ofproto.OFP_NO_BUFFER:
                self.add_flow(datapath, 1, match, flow_actions, msg.buffer_id)
                return # EXIT HERE: Don't call PacketOut if it's buffered!
            else:
                self.add_flow(datapath, 1, match, flow_actions)

        # 5. Execute PacketOut ONLY for unbuffered or flooded packets
        data = None
        if msg.buffer_id == ofproto.OFP_NO_BUFFER:
            data = msg.data

        out = parser.OFPPacketOut(datapath=datapath, buffer_id=msg.buffer_id,
                                  in_port=in_port, actions=out_actions, data=data)
        datapath.send_msg(out)
        
    def close(self):
        """The standard OSKen cleanup method"""
        print("[*] Cleaning up MAC tables and resources...")
        self.mac_to_port.clear()
        # If you called super().close(), it would normally handle this, 
        # but with a manual sys.exit(0), we call it here just in case.
        super(PacketLogger, self).close()

