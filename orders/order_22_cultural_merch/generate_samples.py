from merch_engine import ROOT, generate

if __name__=='__main__':
    data=generate(ROOT/'sample_outputs','sample')
    print('Sample ready:',len(data['summary']['files']),'files + manifest')

